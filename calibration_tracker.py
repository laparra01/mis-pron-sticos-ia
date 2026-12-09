import os
import re
import json
import time
import threading
import requests
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor

from prediction_engine import calculate_brier_score

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
CALIBRATION_FILE = os.path.join(DATA_DIR, "calibration_history.json")

_CAL_LOCK = threading.Lock()
_LAST_SETTLE_TS = 0.0

CURRENT_MODEL_VERSION = "v2_calibrado"
V2_CUTOFF_TS = datetime(2026, 11, 28, 14, 3, 0, tzinfo=timezone(timedelta(hours=-6))).timestamp()


def _infer_model_version(rec: dict) -> str:
    mv = rec.get("model_version")
    if mv in ("v1_anterior", "v2_calibrado"):
        return mv
    rec_ts = float(rec.get("recorded_at") or 0)
    return "v2_calibrado" if rec_ts >= V2_CUTOFF_TS else "v1_anterior"


def _load_store() -> dict:
    try:
        if os.path.exists(CALIBRATION_FILE):
            with open(CALIBRATION_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and isinstance(data.get("records"), dict):
                    return data
    except Exception as ex:
        print(f"[CALIBRATION] Error leyendo historial: {ex}")
    return {"schema_v": 1, "records": {}}


def _save_store(store: dict):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        # Mantener como máximo 2000 registros liquidados más todos los pendientes
        records = store.get("records", {})
        if len(records) > 2500:
            pending_items = {k: v for k, v in records.items() if v.get("status") != "settled"}
            settled_items = sorted(
                ((k, v) for k, v in records.items() if v.get("status") == "settled"),
                key=lambda kv: float(kv[1].get("settled_at") or kv[1].get("timestamp") or 0),
                reverse=True
            )[:2000]
            merged = dict(settled_items)
            merged.update(pending_items)
            store["records"] = merged

        tmp_path = CALIBRATION_FILE + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(store, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, CALIBRATION_FILE)
    except Exception as ex:
        print(f"[CALIBRATION] Error guardando historial: {ex}")


def grade_pick_outcome(recommended_pick: str, home_score: int, away_score: int, home_team: str = "", away_team: str = ""):
    """
    Evalúa determinísticamente si un pick pre-partido acertó (1) o falló (0).
    Soporta picks de Fútbol, NBA y NHL (1X2, Moneyline por equipo, Doble Oportunidad, BTTS, Over/Under y Puck Line).
    """
    if not recommended_pick or home_score is None or away_score is None:
        return None
    txt = str(recommended_pick).strip()
    low = txt.lower()
    h = int(home_score)
    a = int(away_score)
    tot = h + a
    ht_l = (home_team or "").lower().strip()
    at_l = (away_team or "").lower().strip()

    # 1. Doble oportunidad (verificar antes que Victoria Local/Visitante)
    if "local o empate" in low or "empate o local" in low or re.search(r"\b1x\b", low):
        return 1 if h >= a else 0
    if "visita o empate" in low or "visitante o empate" in low or "empate o visita" in low or re.search(r"\bx2\b", low):
        return 1 if a >= h else 0

    # 2. Puck Line / Handicap (+1.5 / -1.5)
    m_hc = re.search(r"([+-]\d+(?:\.\d+)?)\s*(?:puck line|h[aá]ndicap|spread)?", low)
    if "puck line" in low and m_hc:
        hc = float(m_hc.group(1))
        if at_l and at_l in low and not (ht_l and ht_l in low):
            diff_adj = (a + hc) - h
        else:
            diff_adj = (h + hc) - a
        if diff_adj == 0:
            return None
        return 1 if diff_adj > 0 else 0

    # 3. Ambos equipos anotan
    if "btts" in low or re.search(r"ambos\s+(?:equipos\s+)?(?:no\s+)?anotan", low):
        if re.search(r"\bno\b", low) and "sí" not in low and "si" not in re.findall(r"\b\w+\b", low):
            return 1 if (h == 0 or a == 0) else 0
        return 1 if (h > 0 and a > 0) else 0

    # 4. Over / Under líneas
    m_over = re.search(r"(?:over|m[aá]s de)\s*(\d+(?:\.\d+)?)", low)
    if m_over:
        line = float(m_over.group(1))
        if tot == line:
            return None
        return 1 if tot > line else 0

    m_under = re.search(r"(?:under|menos de)\s*(\d+(?:\.\d+)?)", low)
    if m_under:
        line = float(m_under.group(1))
        if tot == line:
            return None
        return 1 if tot < line else 0

    # 5. Moneyline / 1X2 directo (Fútbol, NBA y NHL por equipo)
    if "gana local" in low or "victoria local" in low:
        return 1 if h > a else 0
    if "gana visitante" in low or "gana visita" in low or "victoria visitante" in low or "victoria visita" in low:
        return 1 if a > h else 0
    if "empate" in low:
        return 1 if h == a else 0
    if ("victoria" in low or "gana" in low or "moneyline" in low):
        if ht_l and ht_l in low and not (at_l and at_l in low):
            return 1 if h > a else 0
        if at_l and at_l in low and not (ht_l and ht_l in low):
            return 1 if a > h else 0

    return None


def record_prematch_snapshots(matches: list, allow_update_pending: bool = False) -> int:
    """
    Registra instantáneas pre-partido de los partidos cargados antes del inicio,
    sin sobrescribir partidos ya iniciados o liquidados.
    """
    if not matches:
        return 0
    now = time.time()
    added_or_updated = 0

    with _CAL_LOCK:
        store = _load_store()
        records = store.setdefault("records", {})
        changed = False

        for m in matches:
            if not isinstance(m, dict) or m.get("is_live"):
                continue
            mid = str(m.get("id") or "").strip()
            if not mid:
                continue
            pred = m.get("prediction") or {}
            rec_pick = pred.get("recommended_pick")
            conf = pred.get("confidence")
            ts = float(m.get("timestamp") or 0)
            if not rec_pick or conf is None:
                continue
            try:
                conf_val = round(float(conf), 1)
            except Exception:
                continue
            if conf_val <= 0 or conf_val > 100:
                continue

            existing = records.get(mid)
            # No tocar registros ya liquidados ni partidos que ya iniciaron
            if existing:
                if existing.get("status") in ("settled", "push"):
                    continue
                if ts > 0 and now >= (ts - 120):
                    continue
                existing_mv = _infer_model_version(existing)
                # Si el partido pendiente aún no inicia y quedó congelado con v1_anterior, actualizarlo a v2_calibrado
                if not allow_update_pending and existing_mv == CURRENT_MODEL_VERSION:
                    continue

            # Solo registrar si aún no ha comenzado (o margen de hasta 5 min por reloj local)
            if ts > 0 and now > (ts + 300) and not existing:
                continue

            h_qual = (m.get("home_stats") or {}).get("data_quality") or pred.get("data_quality") or "real_stats"
            a_qual = (m.get("away_stats") or {}).get("data_quality") or h_qual
            if "synthetic_hash" in (h_qual, a_qual):
                dq = "synthetic_hash"
            elif h_qual == "real_xg" and a_qual == "real_xg":
                dq = "real_xg"
            elif "known_catalog" in (h_qual, a_qual):
                dq = "known_catalog"
            else:
                dq = "real_stats"

            records[mid] = {
                "id": mid,
                "match_id": str(m.get("match_id") or mid),
                "espn_league_slug": m.get("espn_league_slug", ""),
                "sport": m.get("sport", "football"),
                "league": m.get("league", ""),
                "home_team": m.get("home_team", ""),
                "away_team": m.get("away_team", ""),
                "date": m.get("date", ""),
                "date_iso": m.get("date_iso", ""),
                "timestamp": ts,
                "recommended_pick": str(rec_pick),
                "prob": conf_val,
                "data_quality": dq,
                "model_version": CURRENT_MODEL_VERSION,
                "status": "pending",
                "recorded_at": now,
            }
            changed = True
            added_or_updated += 1

        if changed:
            _save_store(store)

    return added_or_updated


def _fetch_espn_final_scores_for_dates(sport_path: str, yyyymmdd_list: list) -> dict:
    """Obtiene marcadores finales desde ESPN Scoreboard por event_id."""
    scores = {}
    for d_str in yyyymmdd_list:
        try:
            url = f"https://site.api.espn.com/apis/site/v2/sports/{sport_path}/scoreboard?dates={d_str}"
            r = requests.get(url, timeout=8)
            if r.status_code != 200:
                continue
            for ev in r.json().get("events", []):
                eid = str(ev.get("id") or "")
                st_type = (ev.get("status") or {}).get("type") or {}
                if not (st_type.get("completed") or st_type.get("state") == "post"):
                    continue
                comps = ((ev.get("competitions") or [{}])[0]).get("competitors") or []
                if len(comps) < 2:
                    continue
                h_c = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
                a_c = next((c for c in comps if c.get("homeAway") == "away"), comps[1])
                try:
                    h_sc = int(round(float((h_c.get("score") if not isinstance(h_c.get("score"), dict) else h_c["score"].get("value", 0)) or 0)))
                    a_sc = int(round(float((a_c.get("score") if not isinstance(a_c.get("score"), dict) else a_c["score"].get("value", 0)) or 0)))
                    scores[eid] = (h_sc, a_sc)
                except Exception:
                    pass
        except Exception:
            pass
    return scores


def _fetch_fotmob_final_score(clean_match_id: str):
    try:
        url = f"https://www.fotmob.com/api/data/matchDetails?matchId={clean_match_id}"
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=7)
        if r.status_code != 200:
            return None
        d = r.json()
        st = (d.get("header") or {}).get("status") or {}
        if not st.get("finished"):
            return None
        teams = ((d.get("header") or {}).get("teams") or [])
        if len(teams) >= 2:
            return (int(teams[0].get("score", 0)), int(teams[1].get("score", 0)))
        score_str = st.get("scoreStr", "")
        parts = [p.strip() for p in str(score_str).split("-")]
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            return (int(parts[0]), int(parts[1]))
    except Exception:
        pass
    return None


def _settle_pending_impl(force: bool = False) -> dict:
    """
    Liquida predicciones pendientes cuyos partidos ya finalizaron usando marcadores reales de ESPN y FotMob.
    """
    global _LAST_SETTLE_TS
    now = time.time()
    if not force and (now - _LAST_SETTLE_TS) < 600:
        return {"newly_settled": 0, "candidates_checked": 0}

    with _CAL_LOCK:
        if not force and (now - _LAST_SETTLE_TS) < 600:
            return {"newly_settled": 0, "candidates_checked": 0}
        _LAST_SETTLE_TS = now
        store = _load_store()
        records = store.get("records", {})

        pending_finished_candidates = []
        regraded_count = 0
        regrade_changed = False
        for mid, rec in records.items():
            if rec.get("status") == "settled":
                continue
            if rec.get("status") == "push" and rec.get("home_score") is not None and rec.get("away_score") is not None:
                out_re = grade_pick_outcome(
                    rec.get("recommended_pick"),
                    rec.get("home_score"),
                    rec.get("away_score"),
                    home_team=rec.get("home_team", ""),
                    away_team=rec.get("away_team", "")
                )
                if out_re is not None:
                    rec["status"] = "settled"
                    rec["outcome"] = out_re
                    regraded_count += 1
                    regrade_changed = True
                continue
            ts = float(rec.get("timestamp") or 0)
            sp = rec.get("sport")
            # Fútbol dura ~110 min (6600s); NBA/NHL ~130 min (7800s). La API verifica estado 'finished'/'completed'.
            min_elapsed = 6600 if sp == "football" else 7800
            if ts > 0 and now < (ts + min_elapsed):
                continue
            if ts == 0 and rec.get("date_iso"):
                try:
                    dt_d = datetime.fromisoformat(str(rec["date_iso"])[:10])
                    if (datetime.now() - dt_d).total_seconds() < 36000:
                        continue
                except Exception:
                    continue
            pending_finished_candidates.append(rec)

        if regrade_changed:
            _save_store(store)

    if not pending_finished_candidates:
        return {"newly_settled": regraded_count, "candidates_checked": regraded_count}

    nba_dates = set()
    nhl_dates = set()
    soccer_dates = set()
    soccer_slug_dates = {}
    fotmob_ids = {}

    # Priorizar los más antiguos primero
    pending_finished_candidates.sort(key=lambda r: float(r.get("timestamp") or 0))

    for rec in pending_finished_candidates:
        d_iso = str(rec.get("date_iso") or "")[:10]
        if d_iso and len(d_iso) == 10:
            try:
                base_dt = datetime.strptime(d_iso, "%Y-%m-%d")
                date_variants = [
                    base_dt.strftime("%Y%m%d"),
                    (base_dt + timedelta(days=1)).strftime("%Y%m%d"),
                ]
            except Exception:
                date_variants = []
        else:
            date_variants = []

        sp = rec.get("sport")
        mid = str(rec.get("id") or "")
        if sp == "nba":
            nba_dates.update(date_variants)
        elif sp == "nhl":
            nhl_dates.update(date_variants)
        elif sp == "football" and mid.startswith("espn_soc_"):
            soccer_dates.update(date_variants)
            espn_slug = str(rec.get("espn_league_slug") or "").strip()
            if espn_slug and date_variants:
                soccer_slug_dates.setdefault(espn_slug, set()).update(date_variants)
        elif mid.startswith("fotmob_"):
            clean_id = str(rec.get("match_id") or "").strip()
            if clean_id.isdigit():
                fotmob_ids[mid] = clean_id

    nba_scores = _fetch_espn_final_scores_for_dates("basketball/nba", sorted(nba_dates)[:6]) if nba_dates else {}
    nhl_scores = _fetch_espn_final_scores_for_dates("hockey/nhl", sorted(nhl_dates)[:6]) if nhl_dates else {}
    soccer_scores = _fetch_espn_final_scores_for_dates("soccer/all", sorted(soccer_dates)[:6]) if soccer_dates else {}
    for slug, dset in soccer_slug_dates.items():
        try:
            soccer_scores.update(_fetch_espn_final_scores_for_dates(f"soccer/{slug}", sorted(dset)[:4]))
        except Exception:
            pass

    fotmob_scores = {}
    if fotmob_ids:
        max_batch = 120 if force else 40
        target_items = list(fotmob_ids.items())[:max_batch]
        try:
            with ThreadPoolExecutor(max_workers=10) as ex:
                res_list = list(ex.map(lambda kv: (kv[0], _fetch_fotmob_final_score(kv[1])), target_items))
                for mid, sc in res_list:
                    if sc is not None:
                        fotmob_scores[mid] = sc
        except Exception:
            pass

    settled_count = 0
    with _CAL_LOCK:
        store = _load_store()
        records = store.get("records", {})
        for rec in pending_finished_candidates:
            mid = rec["id"]
            if mid not in records or records[mid].get("status") == "settled":
                continue
            sp = rec.get("sport")
            clean_id = str(rec.get("match_id") or "")
            if not clean_id and mid.startswith("espn_soc_"):
                clean_id = mid.replace("espn_soc_", "")
            score_pair = None
            if sp == "nba":
                score_pair = nba_scores.get(clean_id)
            elif sp == "nhl":
                score_pair = nhl_scores.get(clean_id)
            elif sp == "football" and mid.startswith("espn_soc_"):
                score_pair = soccer_scores.get(clean_id)
            elif mid in fotmob_scores:
                score_pair = fotmob_scores[mid]

            if not score_pair:
                continue

            h_sc, a_sc = score_pair
            outcome = grade_pick_outcome(
                rec.get("recommended_pick"),
                h_sc,
                a_sc,
                home_team=rec.get("home_team", ""),
                away_team=rec.get("away_team", "")
            )
            records[mid]["home_score"] = h_sc
            records[mid]["away_score"] = a_sc
            records[mid]["final_score"] = f"{h_sc} - {a_sc}"
            records[mid]["settled_at"] = time.time()
            if outcome is None:
                records[mid]["status"] = "push"
                records[mid]["outcome"] = None
            else:
                records[mid]["status"] = "settled"
                records[mid]["outcome"] = outcome
                settled_count += 1

        if settled_count > 0 or fotmob_scores:
            _save_store(store)

    return {"newly_settled": settled_count + regraded_count, "candidates_checked": len(pending_finished_candidates) + regraded_count}


def settle_pending_predictions(force: bool = False) -> int:
    return _settle_pending_impl(force=force).get("newly_settled", 0)


def _summarize_group(items: list) -> dict:
    if not items:
        return {
            "sample_size": 0,
            "brier_score": None,
            "log_loss": None,
            "hit_rate": None,
            "avg_prob": None,
            "calibration_gap": None,
            "calibration_status": "Sin muestra aún",
        }
    eval_list = [{"prob": float(it["prob"]), "outcome": int(it["outcome"])} for it in items]
    brier = calculate_brier_score(eval_list)
    hits = sum(int(it["outcome"]) for it in items)
    hit_rate = round((hits / float(len(items))) * 100.0, 1)
    avg_prob = round(sum(float(it["prob"]) for it in items) / float(len(items)), 1)
    return {
        "sample_size": len(items),
        "hits": hits,
        "brier_score": brier["brier_score"],
        "log_loss": brier["log_loss"],
        "hit_rate": hit_rate,
        "avg_prob": avg_prob,
        "calibration_gap": round(hit_rate - avg_prob, 1),
        "calibration_status": brier["calibration_status"],
    }


def get_calibration_report(force_settle: bool = False, version_filter: str = "v2_calibrado") -> dict:
    """
    Retorna el reporte completo de calibración histórica y Brier Score
    por deporte y por rango de probabilidad, separado por versión del modelo (sin exponer cuotas).
    """
    settle_info = _settle_pending_impl(force=force_settle)
    newly_settled = settle_info.get("newly_settled", 0)
    candidates_checked = settle_info.get("candidates_checked", 0)

    with _CAL_LOCK:
        store = _load_store()
        all_records = list((store.get("records") or {}).values())

    ver = version_filter if version_filter in ("v2_calibrado", "v1_anterior", "all") else "v2_calibrado"
    version_counts = {
        "v2_calibrado": {
            "settled": sum(1 for r in all_records if _infer_model_version(r) == "v2_calibrado" and r.get("status") == "settled" and r.get("outcome") in (0, 1)),
            "pending": sum(1 for r in all_records if _infer_model_version(r) == "v2_calibrado" and r.get("status") == "pending"),
        },
        "v1_anterior": {
            "settled": sum(1 for r in all_records if _infer_model_version(r) == "v1_anterior" and r.get("status") == "settled" and r.get("outcome") in (0, 1)),
            "pending": sum(1 for r in all_records if _infer_model_version(r) == "v1_anterior" and r.get("status") == "pending"),
        },
        "all": {
            "settled": sum(1 for r in all_records if r.get("status") == "settled" and r.get("outcome") in (0, 1)),
            "pending": sum(1 for r in all_records if r.get("status") == "pending"),
        },
    }

    records = all_records if ver == "all" else [r for r in all_records if _infer_model_version(r) == ver]

    settled = [r for r in records if r.get("status") == "settled" and r.get("outcome") in (0, 1)]
    pending = [r for r in records if r.get("status") == "pending"]
    next_pending = min((r for r in pending if float(r.get("timestamp") or 0) > 0), key=lambda r: float(r.get("timestamp") or 0), default=None)
    next_pending_label = f"{next_pending.get('home_team')} vs {next_pending.get('away_team')} ({next_pending.get('date')})" if next_pending else ""

    overall = _summarize_group(settled)
    by_sport = {
        sp: _summarize_group([r for r in settled if r.get("sport") == sp])
        for sp in ("football", "nba", "nhl")
    }

    buckets = [
        ("50-60%", [r for r in settled if 50.0 <= float(r.get("prob", 0)) < 60.0]),
        ("60-70%", [r for r in settled if 60.0 <= float(r.get("prob", 0)) < 70.0]),
        ("70%+", [r for r in settled if float(r.get("prob", 0)) >= 70.0]),
    ]
    by_bucket = []
    for label, grp in buckets:
        s = _summarize_group(grp)
        s["label"] = label
        by_bucket.append(s)

    dq_counts = {}
    for r in records:
        dq = r.get("data_quality") or "real_stats"
        dq_counts[dq] = dq_counts.get(dq, 0) + 1

    recent_settled = sorted(
        settled,
        key=lambda r: float(r.get("settled_at") or r.get("timestamp") or 0),
        reverse=True,
    )[:25]

    recent_clean = [
        {
            "match": f"{r.get('home_team', '')} vs {r.get('away_team', '')}",
            "sport": r.get("sport"),
            "league": r.get("league"),
            "date": r.get("date"),
            "recommended_pick": r.get("recommended_pick"),
            "prob": r.get("prob"),
            "final_score": r.get("final_score"),
            "hit": bool(r.get("outcome") == 1),
            "data_quality": r.get("data_quality", "real_stats"),
            "model_version": _infer_model_version(r),
        }
        for r in recent_settled
    ]

    return {
        "success": True,
        "version_filter": ver,
        "version_counts": version_counts,
        "newly_settled": newly_settled,
        "candidates_checked": candidates_checked,
        "next_pending_match": next_pending_label,
        "total_tracked": len(records),
        "settled_count": len(settled),
        "pending_count": len(pending),
        "overall": overall,
        "by_sport": by_sport,
        "by_bucket": by_bucket,
        "data_quality_breakdown": dq_counts,
        "recent_settled": recent_clean,
    }
