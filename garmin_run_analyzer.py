"""Local Garmin running analyzer for FIT files copied from a connected watch."""

from __future__ import annotations

import calendar
import hashlib
import io
import json
import os
import queue
import re
import shutil
import statistics
import sys
import threading
import time
import tkinter as tk
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path, PurePosixPath
from tkinter import filedialog, messagebox, ttk
from typing import Any

from garmin_fit_sdk import Decoder, Stream


ROOT = Path(__file__).resolve().parent
MTP_VENDOR = ROOT / ".vendor" / "mtp-main"
if MTP_VENDOR.is_dir():
    sys.path.insert(0, str(MTP_VENDOR))
FIT_DIR = ROOT / "data" / "fit"
INCOMING_DIR = ROOT / "data" / ".mtp-incoming"
API_INCOMING_DIR = ROOT / "data" / ".api-incoming"
TOKEN_CACHE = ROOT / ".garmin-private" / "bearer-token-cache.json"
RUN_CACHE = ROOT / ".garmin-private" / "run-analysis-cache.json"
RUN_CACHE_VERSION = 1
RUN_CACHE_LOCK = threading.Lock()
DEFAULT_MAX_PACE_S_PER_KM = 5 * 60 + 30
MAX_RATE_LIMIT_RETRIES = 3


@dataclass
class Run:
    key: str
    path: Path
    start: datetime
    distance_m: float
    duration_s: float
    ascent_m: float | None
    sport: str
    self_rpe: float | None
    self_feel: float | None
    average_heart_rate: float | None
    average_power: float | None
    active_lap_paces: list[float]
    active_lap_distances: list[float]
    active_lap_durations: list[float]
    active_lap_heart_rates: list[float | None]
    active_lap_powers: list[float | None]

    @property
    def pace_s_per_km(self) -> float | None:
        if self.distance_m <= 0 or self.duration_s <= 0:
            return None
        return self.duration_s / (self.distance_m / 1000)


def _cache_path_key(path: Path) -> str:
    return str(path.resolve()).casefold()


def _serialize_run(run: Run) -> dict[str, Any]:
    return {
        "key": run.key,
        "start": run.start.isoformat(),
        "distance_m": run.distance_m,
        "duration_s": run.duration_s,
        "ascent_m": run.ascent_m,
        "sport": run.sport,
        "self_rpe": run.self_rpe,
        "self_feel": run.self_feel,
        "average_heart_rate": run.average_heart_rate,
        "average_power": run.average_power,
        "active_lap_paces": run.active_lap_paces,
        "active_lap_distances": run.active_lap_distances,
        "active_lap_durations": run.active_lap_durations,
        "active_lap_heart_rates": run.active_lap_heart_rates,
        "active_lap_powers": run.active_lap_powers,
    }


def _deserialize_run(path: Path, payload: Any) -> Run:
    if not isinstance(payload, dict):
        raise ValueError("Vahemälukirje kuju ei sobi.")

    def optional_float(value: Any) -> float | None:
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Vahemälus on vigane arvväli.")
        return float(value)

    def float_list(name: str) -> list[float]:
        values = payload.get(name)
        if not isinstance(values, list):
            raise ValueError("Vahemälus on vigane lõikude loend.")
        result = [optional_float(value) for value in values]
        if any(value is None for value in result):
            raise ValueError("Vahemälus on tühi lõigu väärtus.")
        return [float(value) for value in result]

    heart_rates = payload.get("active_lap_heart_rates")
    if not isinstance(heart_rates, list):
        raise ValueError("Vahemälus on vigane pulsiloend.")
    heart_rate_values = [optional_float(value) for value in heart_rates]
    powers = payload.get("active_lap_powers")
    if powers is None:
        power_values = [None] * len(payload.get("active_lap_paces", []))
    elif isinstance(powers, list):
        power_values = [optional_float(value) for value in powers]
    else:
        raise ValueError("Vahemälus on vigane võimsuse loend.")

    return Run(
        key=str(payload["key"]),
        path=path,
        start=datetime.fromisoformat(str(payload["start"])),
        distance_m=float(optional_float(payload["distance_m"])),
        duration_s=float(optional_float(payload["duration_s"])),
        ascent_m=optional_float(payload.get("ascent_m")),
        sport=str(payload.get("sport") or ""),
        self_rpe=optional_float(payload.get("self_rpe")),
        self_feel=optional_float(payload.get("self_feel")),
        average_heart_rate=optional_float(payload.get("average_heart_rate")),
        average_power=optional_float(payload.get("average_power")),
        active_lap_paces=float_list("active_lap_paces"),
        active_lap_distances=float_list("active_lap_distances"),
        active_lap_durations=float_list("active_lap_durations"),
        active_lap_heart_rates=heart_rate_values,
        active_lap_powers=power_values,
    )


def _cache_record(stat: os.stat_result, status: str, run: Run | None = None) -> dict[str, Any]:
    record: dict[str, Any] = {
        "size": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
        "status": status,
    }
    if run is not None:
        record["run"] = _serialize_run(run)
    return record


def _save_run_cache_entries(entries: dict[str, dict[str, Any]]) -> bool:
    """Merge cache updates with existing entries and replace the JSON atomically."""
    if not entries:
        return True
    temp_path = RUN_CACHE.with_name(RUN_CACHE.name + ".tmp")
    try:
        with RUN_CACHE_LOCK:
            try:
                payload = json.loads(RUN_CACHE.read_text(encoding="utf-8"))
            except (OSError, ValueError, TypeError):
                payload = {}
            files = payload.get("files", {}) if (
                isinstance(payload, dict) and payload.get("version") == RUN_CACHE_VERSION
            ) else {}
            if not isinstance(files, dict):
                files = {}
            files.update(entries)
            RUN_CACHE.parent.mkdir(parents=True, exist_ok=True)
            temp_path.write_text(
                json.dumps(
                    {"version": RUN_CACHE_VERSION, "files": files},
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
                encoding="utf-8",
            )
            os.replace(temp_path, RUN_CACHE)
        return True
    except (OSError, TypeError, ValueError):
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def _message_list(messages: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    for key, value in messages.items():
        if kind in key.lower() and isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    return []


def _safe_number(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _safe_heart_rate(value: Any) -> float | None:
    heart_rate = _safe_number(value)
    return heart_rate if heart_rate is not None and heart_rate > 0 else None


def _safe_power(value: Any) -> float | None:
    power = _safe_number(value)
    return power if power is not None and power > 0 else None


def _fit_storage_path(digest: str, source_name: str) -> Path:
    candidate = FIT_DIR / source_name
    if not candidate.exists() or hashlib.sha256(candidate.read_bytes()).hexdigest() == digest:
        return candidate

    source_path = Path(source_name)
    for length in (8, 16, len(digest)):
        candidate = FIT_DIR / f"{source_path.stem}-{digest[:length]}{source_path.suffix}"
        if not candidate.exists() or hashlib.sha256(candidate.read_bytes()).hexdigest() == digest:
            return candidate
    return FIT_DIR / f"{digest}-{source_name}"


def _zip_member_mtime(member: zipfile.ZipInfo) -> float:
    """Return the ZIP member's local modification time as a filesystem timestamp."""
    return datetime(*member.date_time).timestamp()


def _extract_api_key(file_contents: str) -> str:
    contents = file_contents.lstrip("\ufeff")
    token_pattern = r"([A-Za-z0-9._~+/=-]+)"
    patterns = (
        rf"(?i)authorization\s*:\s*apikey\s+['\"]?{token_pattern}",
        rf"(?im)^\s*(?:api[_ -]?key|apikey)\s*[:=]\s*['\"]?{token_pattern}",
    )
    for pattern in patterns:
        match = re.search(pattern, contents)
        if match:
            return match.group(1).strip()

    first_line = next((line.strip() for line in contents.splitlines() if line.strip()), "")
    if re.fullmatch(token_pattern, first_line):
        return first_line
    raise ValueError("Failist ei leitud API võtit. Lisa võtmefaili võti eraldi reale või Authorization-päisesse.")


def _redact_secrets(message: str, secrets: list[str]) -> str:
    for secret in secrets:
        if secret:
            message = message.replace(secret, "[PEIDETUD]")
    return message


def _rate_limit_retry_seconds(error: Exception, retry_number: int) -> int | None:
    if getattr(error, "status_code", None) != 429:
        return None
    try:
        details = json.loads(getattr(error, "response_text", ""))
        retry_seconds = float(details.get("retryInSeconds"))
        return max(1, int(retry_seconds + 0.999))
    except (AttributeError, TypeError, ValueError, OverflowError, json.JSONDecodeError):
        return min(60, 2 ** max(0, retry_number - 1))


def _format_eta(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    if total < 60:
        return f"{total} s"
    minutes, remainder = divmod(total, 60)
    if minutes < 60:
        return f"{minutes} min {remainder} s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes} min"


def _activity_items(response: Any) -> list[dict[str, Any]]:
    if isinstance(response, list):
        items = response
    elif isinstance(response, dict):
        items = next(
            (
                response[key]
                for key in ("activities", "activityList", "data", "results", "items")
                if isinstance(response.get(key), list)
            ),
            None,
        )
        if items is None:
            if not response:
                return []
            raise RuntimeError("Garmin tagastas tundmatu tegevuste vastuse kuju.")
    else:
        raise RuntimeError("Garmin tagastas tundmatu tegevuste vastuse tüübi.")
    if not all(isinstance(item, dict) for item in items):
        raise RuntimeError("Garmin tagastas ootamatu tegevuse kirje.")
    return items


def decode_run(path: Path) -> Run | None:
    stream = Stream.from_file(str(path))
    decoder = Decoder(stream)
    if not decoder.is_fit():
        return None
    messages, errors = decoder.read()
    if errors:
        raise ValueError("FIT faili lugemisel tekkis viga: " + "; ".join(map(str, errors[:2])))

    sessions = _message_list(messages, "session")
    if not sessions:
        return None
    session = sessions[0]
    sport = str(session.get("sport") or "").lower()
    sub_sport = str(session.get("sub_sport") or "").lower()
    if "run" not in sport and "run" not in sub_sport:
        return None

    records = _message_list(messages, "record")
    distance_m = _safe_number(session.get("total_distance"))
    if not distance_m:
        distances = [_safe_number(row.get("distance")) for row in records]
        distances = [value for value in distances if value is not None]
        distance_m = max(distances, default=0.0)

    duration_s = _safe_number(session.get("total_timer_time"))
    if not duration_s:
        duration_s = _safe_number(session.get("total_elapsed_time")) or 0.0

    started = session.get("start_time")
    if not isinstance(started, datetime):
        timestamps = [row.get("timestamp") for row in records]
        timestamps = [value for value in timestamps if isinstance(value, datetime)]
        started = min(timestamps) if timestamps else None
    if not isinstance(started, datetime):
        return None

    ascent_m = _safe_number(session.get("total_ascent"))
    active_lap_paces: list[float] = []
    active_lap_distances: list[float] = []
    active_lap_durations: list[float] = []
    active_lap_heart_rates: list[float | None] = []
    active_lap_powers: list[float | None] = []
    for lap in _message_list(messages, "lap"):
        if str(lap.get("intensity") or "").lower() != "active":
            continue
        distance = _safe_number(lap.get("total_distance")) or 0.0
        duration = _safe_number(lap.get("total_timer_time")) or _safe_number(
            lap.get("total_elapsed_time")
        ) or 0.0
        if distance > 0 and duration > 0:
            active_lap_paces.append(duration / (distance / 1000))
            active_lap_distances.append(distance)
            active_lap_durations.append(duration)
            active_lap_heart_rates.append(_safe_heart_rate(lap.get("avg_heart_rate")))
            active_lap_powers.append(_safe_power(lap.get("avg_power")))

    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return Run(
        key=digest,
        path=path,
        start=started,
        distance_m=distance_m or 0.0,
        duration_s=duration_s,
        ascent_m=ascent_m,
        sport=sport or sub_sport or "unknown",
        self_rpe=(
            _safe_number(session.get("workout_rpe")) / 10
            if _safe_number(session.get("workout_rpe")) is not None
            else None
        ),
        self_feel=_safe_number(session.get("workout_feel")),
        average_heart_rate=_safe_heart_rate(session.get("avg_heart_rate")),
        average_power=_safe_power(session.get("avg_power")),
        active_lap_paces=active_lap_paces,
        active_lap_distances=active_lap_distances,
        active_lap_durations=active_lap_durations,
        active_lap_heart_rates=active_lap_heart_rates,
        active_lap_powers=active_lap_powers,
    )


def _qualifying_work_laps(
    run: Run, min_pace: float | None = None, max_pace: float | None = DEFAULT_MAX_PACE_S_PER_KM
) -> list[tuple[float, float, float]]:
    return [
        (pace, distance, duration)
        for pace, distance, duration in zip(
            run.active_lap_paces, run.active_lap_distances, run.active_lap_durations
        )
        if (min_pace is None or pace >= min_pace)
        and (max_pace is None or pace <= max_pace)
    ]


def _qualifying_work_laps_with_heart_rate(
    run: Run, min_pace: float | None = None, max_pace: float | None = DEFAULT_MAX_PACE_S_PER_KM
) -> list[tuple[float, float, float, float | None]]:
    return [
        (pace, distance, duration, heart_rate)
        for pace, distance, duration, heart_rate in zip(
            run.active_lap_paces,
            run.active_lap_distances,
            run.active_lap_durations,
            run.active_lap_heart_rates,
        )
        if (min_pace is None or pace >= min_pace)
        and (max_pace is None or pace <= max_pace)
    ]


def _qualifying_work_laps_with_power(
    run: Run, min_pace: float | None = None, max_pace: float | None = DEFAULT_MAX_PACE_S_PER_KM
) -> list[tuple[float, float, float, float | None]]:
    return [
        (pace, distance, duration, power)
        for pace, distance, duration, power in zip(
            run.active_lap_paces,
            run.active_lap_distances,
            run.active_lap_durations,
            run.active_lap_powers,
        )
        if (min_pace is None or pace >= min_pace)
        and (max_pace is None or pace <= max_pace)
    ]


def discover_activity_folders() -> list[Path]:
    """Find common Garmin mass-storage activity folders on Windows drive letters."""
    folders: list[Path] = []
    if os.name != "nt":
        return folders
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        drive = Path(f"{letter}:\\")
        activity = drive / "GARMIN" / "ACTIVITY"
        if activity.is_dir():
            folders.append(activity)
    return folders


def _mtp_activity_folders(device: Any) -> list[Any]:
    """Find GARMIN/ACTIVITY folders through Windows Portable Devices (MTP)."""
    found: list[Any] = []
    pending = list(device.get_content())
    while pending:
        node = pending.pop()
        if getattr(node, "content_type", -1) not in (0, 1):  # WPD storage or directory
            continue
        children = list(node.get_children())
        if str(getattr(node, "name", "")).casefold() == "garmin":
            found.extend(
                child for child in children
                if str(getattr(child, "name", "")).casefold() == "activity"
            )
            continue
        pending.extend(child for child in children if getattr(child, "content_type", -1) in (0, 1))
    return found


def download_mtp_fit_files(status_callback: Any = None) -> tuple[list[Path], list[str], str | None]:
    """Download FIT files from connected MTP devices to a temporary local folder."""
    try:
        from mtp.win_access import get_portable_devices
    except ImportError:
        return [], [], "MTP toe tugi puudub. Käivita setup_run_analyzer.ps1 uuesti."

    INCOMING_DIR.mkdir(parents=True, exist_ok=True)
    try:
        devices = get_portable_devices()
    except Exception as exc:
        return [], [], f"Windowsi MTP-seadmete päring ebaõnnestus: {exc}"

    downloaded: list[Path] = []
    device_names: list[str] = []
    errors: list[str] = []
    for device in devices:
        device_names.append(str(getattr(device, "name", "Garmin")))
        try:
            activities = _mtp_activity_folders(device)
            for activity_folder in activities:
                pending = [activity_folder]
                while pending:
                    folder = pending.pop()
                    try:
                        children = list(folder.get_children())
                    except Exception as exc:
                        errors.append(f"{getattr(folder, 'full_filename', folder)}: {exc}")
                        continue
                    for item in children:
                        content_type = getattr(item, "content_type", -1)
                        if content_type in (0, 1):
                            pending.append(item)
                        elif str(getattr(item, "name", "")).casefold().endswith(".fit"):
                            identity = f"{getattr(device, 'devicename', device.name)}|{item.full_filename}"
                            temp_path = INCOMING_DIR / (hashlib.sha256(identity.encode()).hexdigest() + ".fit")
                            try:
                                temp_path.unlink(missing_ok=True)
                                item.download_file(str(temp_path))
                                downloaded.append(temp_path)
                                if status_callback and len(downloaded) % 25 == 0:
                                    status_callback(f"Kellast loetud {len(downloaded)} FIT-faili…")
                            except Exception as exc:
                                temp_path.unlink(missing_ok=True)
                                errors.append(f"{item.name}: {exc}")
            if status_callback:
                status_callback(f"MTP-seade läbi vaadatud: {device.name}")
        except Exception as exc:
            errors.append(f"{getattr(device, 'name', 'Garmin')}: {exc}")
        finally:
            try:
                device.close()
            except Exception:
                pass

    error_summary = "; ".join(errors[:3]) if errors else None
    return downloaded, device_names, error_summary


def fit_files_under(folder: Path) -> list[Path]:
    if folder.name.lower() == "activity":
        root = folder
    else:
        candidate = folder / "GARMIN" / "ACTIVITY"
        root = candidate if candidate.is_dir() else folder
    try:
        return sorted(path for path in root.rglob("*") if path.is_file() and path.suffix.lower() == ".fit")
    except OSError:
        return []


class RunAnalyzer(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Garmini jooksuanalüüs")
        self.geometry("1020x700")
        self.minsize(840, 560)
        self.runs: dict[str, Run] = {}
        self.start_date_var = tk.StringVar(value="")
        self.end_date_var = tk.StringVar(value="")
        self.min_pace_var = tk.StringVar(value="")
        self.max_pace_var = tk.StringVar(value="5:30")
        self.run_filter_var = tk.StringVar(value="Kõik jooksud")
        self.metric_var = tk.StringVar(value="RPE")
        self._date_defaults_set = False
        self._local_load_queue: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._api_import_queue: queue.Queue[tuple[str, Any]] = queue.Queue()
        self._api_import_running = False
        self._table_sort_values: dict[str, dict[str, Any]] = {}
        self._heading_titles: dict[str, str] = {}
        self._active_sort_column: str | None = "date"
        self._active_sort_descending = True
        self._visible_runs: list[Run] = []
        self._chart_pace_limits: tuple[float | None, float | None] = (None, None)
        self._chart_active_only = False
        self._build_ui()
        self._refresh()
        self._start_local_file_load()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self, padding=14)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="Garmini jooksuanalüüs", font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(
            outer,
            text="Tempot saab analüüsida RPE, pulsisageduse või Poweri järgi. Aktiivlõikude režiimis jäetakse soojendus ja taastumine välja.",
            wraplength=940,
        ).pack(anchor="w", pady=(4, 12))

        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=(0, 10))
        ttk.Button(actions, text="Otsi ühendatud Garmini kella", command=self._scan_watch).pack(side="left")
        ttk.Button(actions, text="Vali FIT-kaust…", command=self._choose_folder).pack(side="left", padx=8)
        ttk.Button(actions, text="Vali FIT-failid…", command=self._choose_files).pack(side="left")
        self.api_button = ttk.Button(actions, text="Impordi API-st…", command=self._import_from_api)
        self.api_button.pack(side="left", padx=8)
        date_filter = ttk.Frame(outer)
        date_filter.pack(fill="x", pady=(0, 8))
        ttk.Label(date_filter, text="Analüüsi kuupäevavahemik:").pack(side="left", padx=(0, 8))
        ttk.Label(date_filter, text="Alates").pack(side="left")
        self.start_date_entry = ttk.Entry(date_filter, textvariable=self.start_date_var, width=12)
        self.start_date_entry.pack(side="left", padx=(4, 3))
        ttk.Button(
            date_filter, text="Vali kuupäev…", command=lambda: self._open_calendar(self.start_date_var)
        ).pack(side="left", padx=(0, 10))
        ttk.Label(date_filter, text="Kuni").pack(side="left")
        self.end_date_entry = ttk.Entry(date_filter, textvariable=self.end_date_var, width=12)
        self.end_date_entry.pack(side="left", padx=(4, 3))
        ttk.Button(
            date_filter, text="Vali kuupäev…", command=lambda: self._open_calendar(self.end_date_var)
        ).pack(side="left", padx=(0, 8))
        ttk.Button(date_filter, text="Kuva kõik kuupäevad", command=self._clear_date_filter).pack(side="left")
        for entry in (self.start_date_entry, self.end_date_entry):
            entry.bind("<Return>", lambda _event: self._refresh())
            entry.bind("<FocusOut>", lambda _event: self._refresh())

        run_filter = ttk.Frame(outer)
        run_filter.pack(fill="x", pady=(0, 8))
        ttk.Label(run_filter, text="Analüüsi jooksud:").pack(side="left", padx=(0, 8))
        self.run_filter_choice = ttk.Combobox(
            run_filter,
            textvariable=self.run_filter_var,
            values=("Kõik jooksud", "Ainult aktiivlõikudega"),
            state="readonly",
            width=24,
        )
        self.run_filter_choice.pack(side="left")
        self.run_filter_choice.bind("<<ComboboxSelected>>", lambda _event: self._refresh())

        metric_filter = ttk.Frame(outer)
        metric_filter.pack(fill="x", pady=(0, 8))
        ttk.Label(metric_filter, text="Pingutuse mõõdik:").pack(side="left", padx=(0, 8))
        self.metric_choice = ttk.Combobox(
            metric_filter,
            textvariable=self.metric_var,
            values=("RPE", "Pulsisagedus", "Power"),
            state="readonly",
            width=18,
        )
        self.metric_choice.pack(side="left")
        self.metric_choice.bind("<<ComboboxSelected>>", lambda _event: self._refresh())

        pace_filter = ttk.Frame(outer)
        pace_filter.pack(fill="x", pady=(0, 8))
        ttk.Label(pace_filter, text="Analüüsitav tempovahemik (min/km, m:ss):").pack(side="left", padx=(0, 8))
        ttk.Label(pace_filter, text="Alates (kiireim)").pack(side="left")
        self.min_pace_entry = ttk.Entry(pace_filter, textvariable=self.min_pace_var, width=7)
        self.min_pace_entry.pack(side="left", padx=(4, 8))
        ttk.Label(pace_filter, text="kuni (aeglaseim)").pack(side="left")
        self.max_pace_entry = ttk.Entry(pace_filter, textvariable=self.max_pace_var, width=7)
        self.max_pace_entry.pack(side="left", padx=(4, 8))
        ttk.Button(pace_filter, text="Rakenda", command=self._refresh).pack(side="left")
        ttk.Button(pace_filter, text="Kõik aktiivlõigud", command=self._clear_pace_filter).pack(side="left", padx=8)
        for entry in (self.min_pace_entry, self.max_pace_entry):
            entry.bind("<Return>", lambda _event: self._refresh())

        self.load_progress = ttk.Progressbar(outer, mode="determinate", maximum=1)
        self.load_progress.pack(fill="x", pady=(0, 3))
        self.load_status = tk.StringVar(value="")
        ttk.Label(outer, textvariable=self.load_status, foreground="#555", wraplength=950).pack(anchor="w")

        self.api_progress_frame = ttk.Frame(outer)
        self.api_progress = ttk.Progressbar(self.api_progress_frame, mode="determinate", maximum=1)
        self.api_progress.pack(fill="x", pady=(3, 2))
        self.api_progress_status = tk.StringVar(value="")
        ttk.Label(
            self.api_progress_frame,
            textvariable=self.api_progress_status,
            foreground="#333",
            wraplength=950,
        ).pack(anchor="w")

        columns = (
            "date", "self_rating", "distance", "duration", "active_laps",
            "work_pace", "work_time", "work_distance", "ascent",
        )
        self.table = ttk.Treeview(outer, columns=columns, show="headings", selectmode="browse", height=16)
        headers = {
            "date": ("Kuupäev", 130),
            "self_rating": ("Enesehinnang", 180),
            "distance": ("Distants", 100),
            "duration": ("Aeg", 90),
            "active_laps": ("Valitud lõikeid", 100),
            "work_pace": ("Töötempo", 105),
            "work_time": ("Töömin", 75),
            "work_distance": ("Töökilomeetrid", 110),
            "ascent": ("Tõus", 80),
        }
        self._heading_titles = {column: title for column, (title, _width) in headers.items()}
        for col, (title, width) in headers.items():
            self.table.heading(
                col,
                text=title,
                command=lambda column=col: self._sort_table(column),
            )
            self.table.column(col, width=width, anchor="center")
        self.table.pack(fill="both", expand=True)

        summary_heading = ttk.Frame(outer)
        summary_heading.pack(fill="x", pady=(4, 2))
        ttk.Label(summary_heading, text="Kokkuvõte", font=("Segoe UI", 12, "bold")).pack(side="left")
        ttk.Button(
            summary_heading,
            text="Valitud perioodi jooksuarengu vaade",
            command=self._show_development_view,
        ).pack(side="right")
        summary_box = ttk.Frame(outer)
        summary_box.pack(fill="x")
        self.summary = tk.Text(summary_box, height=14, wrap="word", state="disabled", font=("Consolas", 10))
        summary_scroll = ttk.Scrollbar(summary_box, orient="vertical", command=self.summary.yview)
        self.summary.configure(yscrollcommand=summary_scroll.set)
        self.summary.pack(side="left", fill="both", expand=True)
        summary_scroll.pack(side="right", fill="y")
        self.status = tk.StringVar(value="Ühenda kell USB-ga ja vajuta otsingunuppu või vali Activity-kaust.")
        ttk.Label(outer, textvariable=self.status, foreground="#555", wraplength=950).pack(anchor="w", pady=(8, 0))

    def _start_local_file_load(self) -> None:
        FIT_DIR.mkdir(parents=True, exist_ok=True)
        unparsed_dir = ROOT / "data" / "unparsed"
        paths = sorted(FIT_DIR.glob("*.fit")) + sorted(unparsed_dir.glob("*.fit"))
        if not paths:
            self.load_status.set("Kohalikke FIT-faile ei leitud.")
            return

        self.load_progress.configure(maximum=len(paths), value=0)
        self.load_status.set(f"Laadin kohalikke FIT-faile taustal: 0/{len(paths)}…")
        worker = threading.Thread(
            target=self._load_local_files,
            args=(paths, unparsed_dir),
            daemon=True,
            name="fit-startup-loader",
        )
        worker.start()
        self.after(100, self._process_local_file_queue)

    def _load_local_files(self, paths: list[Path], unparsed_dir: Path) -> None:
        loaded: dict[str, Run] = {}
        skipped = 0
        errors = 0
        examples: list[str] = []
        recovered = 0
        cache_hits = 0
        decoded = 0
        total = len(paths)
        try:
            cache_payload = json.loads(RUN_CACHE.read_text(encoding="utf-8"))
            cached_files = (
                cache_payload.get("files", {})
                if isinstance(cache_payload, dict) and cache_payload.get("version") == RUN_CACHE_VERSION
                else {}
            )
            if not isinstance(cached_files, dict):
                cached_files = {}
        except (OSError, ValueError, TypeError):
            cached_files = {}

        updated_cache: dict[str, dict[str, Any]] = {}
        for index, path in enumerate(paths, start=1):
            try:
                stat = path.stat()
                path_key = _cache_path_key(path)
                entry = cached_files.get(path_key)
                cache_hit = False
                cache_status: str | None = None
                run: Run | None = None
                if (
                    isinstance(entry, dict)
                    and entry.get("size") == stat.st_size
                    and entry.get("mtime_ns") == stat.st_mtime_ns
                ):
                    if entry.get("status") == "run":
                        try:
                            run = _deserialize_run(path, entry.get("run"))
                            cache_entry = entry.get("run")
                            if (
                                isinstance(cache_entry, dict)
                                and "average_power" in cache_entry
                                and "active_lap_powers" in cache_entry
                            ):
                                cache_status = "run"
                                cache_hit = True
                        except (KeyError, TypeError, ValueError, OverflowError):
                            pass
                    elif entry.get("status") == "skipped":
                        cache_status = "skipped"
                        cache_hit = True

                if cache_hit:
                    cache_hits += 1
                else:
                    decoded += 1
                    run = decode_run(path)
                    cache_status = "run" if run else "skipped"

                if run:
                    if path.parent == unparsed_dir:
                        target = FIT_DIR / f"{run.key}.fit"
                        if target.exists():
                            path.unlink(missing_ok=True)
                        else:
                            shutil.move(str(path), str(target))
                        run.path = target
                        recovered += 1
                    loaded[run.key] = run
                    cached_path_stat = run.path.stat()
                    updated_cache[_cache_path_key(run.path)] = _cache_record(
                        cached_path_stat, "run", run
                    )
                else:
                    skipped += 1
                    if cache_status == "skipped":
                        updated_cache[path_key] = _cache_record(stat, "skipped")
            except Exception as exc:
                errors += 1
                if len(examples) < 3:
                    examples.append(f"{path.name}: {exc}")
            if index % 5 == 0 or index == total:
                self._local_load_queue.put(("progress", (index, total, cache_hits, decoded)))

        cache_saved = _save_run_cache_entries(updated_cache)

        self._local_load_queue.put(
            ("done", (loaded, skipped, errors, examples, recovered, cache_hits, decoded, cache_saved))
        )

    def _process_local_file_queue(self) -> None:
        while True:
            try:
                kind, payload = self._local_load_queue.get_nowait()
            except queue.Empty:
                break
            if kind == "progress":
                done, total, cache_hits, decoded = payload
                self.load_progress.configure(maximum=total, value=done)
                self.load_status.set(
                    f"Laadin kohalikke FIT-faile: {done}/{total} · "
                    f"vahemälust {cache_hits}, dekodeeritud {decoded}…"
                )
            elif kind == "done":
                loaded, skipped, errors, examples, recovered, cache_hits, decoded, cache_saved = payload
                self.runs.update(loaded)
                self._refresh()
                self.load_progress.configure(value=self.load_progress["maximum"])
                summary = (
                    f"Kohalike FIT-failide laadimine valmis: {len(loaded)} jooksu "
                    f"(vahemälust {cache_hits}, dekodeeritud {decoded})."
                )
                if recovered:
                    summary += f" Taastasin {recovered} varasemat jooksu."
                if skipped:
                    summary += f" {skipped} faili ei olnud jooksud."
                if errors:
                    summary += f" {errors} faili lugemisel tekkis viga."
                    if examples:
                        summary += f" Näide: {examples[0]}"
                if not cache_saved:
                    summary += " Vahemälu salvestamine ebaõnnestus; järgmisel käivitusel loetakse failid uuesti."
                self.load_status.set(summary)
                return
        self.after(100, self._process_local_file_queue)

    def _scan_watch(self) -> None:
        folders = discover_activity_folders()
        paths = [path for folder in folders for path in fit_files_under(folder)]
        self.status.set("Otsin ühendatud kella FIT-faile…")
        self.update_idletasks()
        mtp_paths, device_names, mtp_error = download_mtp_fit_files(
            lambda text: (self.status.set(text), self.update_idletasks())
        )
        paths.extend(mtp_paths)
        if not paths and not device_names and mtp_error:
            messagebox.showerror("Kella otsing ebaõnnestus", mtp_error)
            self.status.set("Kella ei leitud. Vali FIT-kaust või failid käsitsi.")
            return
        if not paths:
            if device_names:
                messagebox.showinfo(
                    "Tegevusfaile ei leitud",
                    f"Seade tuvastati ({', '.join(device_names)}), kuid GARMIN\\ACTIVITY alt ei leitud FIT-faile.",
                )
            else:
                messagebox.showinfo("Kella ei leitud", "Ühtegi ühendatud Garmini kella ei leitud.")
            self.status.set("Kella otsing lõpetatud; FIT-faile ei leitud.")
            return
        added, skipped, errors, _examples = self._import_files(paths)
        for path in mtp_paths:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        try:
            INCOMING_DIR.rmdir()
        except OSError:
            pass
        if mtp_error:
            self.status.set(f"Import: {added} jooksu, {skipped} vahele jäetud, {errors} viga. {mtp_error}")
        elif device_names:
            self.status.set(
                f"Seade(d): {', '.join(device_names)}. {len(paths)} FIT-faili leitud; "
                f"{added} jooksu lisatud, {skipped} vahele jäetud, {errors} viga."
            )

    def _clear_date_filter(self) -> None:
        self.start_date_var.set("")
        self.end_date_var.set("")
        self._date_defaults_set = True
        self._refresh()

    def _clear_pace_filter(self) -> None:
        self.min_pace_var.set("")
        self.max_pace_var.set("")
        self._refresh()

    def _open_calendar(
        self, target_var: tk.StringVar, *, refresh_analysis: bool = True, parent: tk.Misc | None = None
    ) -> None:
        try:
            selected = date.fromisoformat(target_var.get())
        except ValueError:
            selected = date.today()
        month = [selected.replace(day=1)]

        owner = parent or self
        popup = tk.Toplevel(owner)
        popup.title("Vali kuupäev")
        popup.transient(owner)
        popup.resizable(False, False)
        popup.grab_set()

        header = ttk.Frame(popup, padding=(8, 8, 8, 4))
        header.pack(fill="x")
        body = ttk.Frame(popup, padding=(8, 0, 8, 8))
        body.pack()
        month_names = (
            "jaanuar", "veebruar", "märts", "aprill", "mai", "juuni",
            "juuli", "august", "september", "oktoober", "november", "detsember",
        )
        month_var = tk.StringVar(value=month_names[month[0].month - 1])
        year_var = tk.StringVar(value=str(month[0].year))
        year_start = min(1980, month[0].year)
        year_end = max(date.today().year + 2, month[0].year)
        year_values = tuple(str(year) for year in range(year_start, year_end + 1))

        def shift_month(delta: int) -> None:
            current = month[0]
            index = current.year * 12 + current.month - 1 + delta
            month[0] = date(index // 12, index % 12 + 1, 1)
            render_month()

        def select_month_or_year(_event: Any = None) -> None:
            month[0] = date(int(year_var.get()), month_names.index(month_var.get()) + 1, 1)
            render_month()

        ttk.Button(header, text="‹", width=3, command=lambda: shift_month(-1)).pack(side="left")
        month_choice = ttk.Combobox(
            header, textvariable=month_var, values=month_names, state="readonly", width=11
        )
        month_choice.pack(side="left", padx=(4, 2))
        year_choice = ttk.Combobox(
            header, textvariable=year_var, values=year_values, state="readonly", width=6
        )
        year_choice.pack(side="left", padx=2)
        ttk.Button(header, text="›", width=3, command=lambda: shift_month(1)).pack(side="left")
        month_choice.bind("<<ComboboxSelected>>", select_month_or_year)
        year_choice.bind("<<ComboboxSelected>>", select_month_or_year)

        def choose_day(day_number: int) -> None:
            target_var.set(month[0].replace(day=day_number).isoformat())
            popup.destroy()
            if refresh_analysis:
                self._refresh()

        def render_month() -> None:
            month_var.set(month_names[month[0].month - 1])
            year_var.set(str(month[0].year))
            for child in body.winfo_children():
                child.destroy()
            for column, weekday in enumerate(("E", "T", "K", "N", "R", "L", "P")):
                ttk.Label(body, text=weekday, width=4, anchor="center").grid(row=0, column=column, pady=(0, 4))
            for row, week in enumerate(calendar.Calendar(firstweekday=0).monthdayscalendar(
                month[0].year, month[0].month
            ), start=1):
                for column, day_number in enumerate(week):
                    if day_number:
                        ttk.Button(
                            body,
                            text=str(day_number),
                            width=4,
                            command=lambda value=day_number: choose_day(value),
                        ).grid(row=row, column=column, padx=1, pady=1)

        render_month()

    def _choose_folder(self) -> None:
        folder = filedialog.askdirectory(title="Vali Garmin Activity-kaust või FIT-failidega kaust")
        if folder:
            self._import_files(fit_files_under(Path(folder)))

    def _choose_files(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Vali Garmin FIT-failid",
            filetypes=(("FIT-failid", "*.fit"), ("Kõik failid", "*.*")),
        )
        if paths:
            self._import_files([Path(path) for path in paths])

    def _import_from_api(self) -> None:
        start_var = tk.StringVar(value=self.start_date_var.get() or "2025-01-01")
        end_var = tk.StringVar(value=self.end_date_var.get() or "2025-12-31")
        dialog = tk.Toplevel(self)
        dialog.title("Vali API impordi kuupäevavahemik")
        dialog.transient(self)
        dialog.resizable(False, False)
        dialog.grab_set()

        content = ttk.Frame(dialog, padding=14)
        content.pack(fill="both", expand=True)
        ttk.Label(content, text="Vali, millise ajavahemiku jooksud Garmin Connectist alla laadida.").pack(
            anchor="w", pady=(0, 10)
        )

        fields = ttk.Frame(content)
        fields.pack(fill="x")
        ttk.Label(fields, text="Alates").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=4)
        start_entry = ttk.Entry(fields, textvariable=start_var, width=13)
        start_entry.grid(row=0, column=1, padx=(0, 4), pady=4)
        ttk.Button(
            fields,
            text="Kalender…",
            command=lambda: self._open_calendar(start_var, refresh_analysis=False, parent=dialog),
        ).grid(row=0, column=2, padx=(0, 12), pady=4)
        ttk.Label(fields, text="Kuni").grid(row=0, column=3, sticky="w", padx=(0, 6), pady=4)
        end_entry = ttk.Entry(fields, textvariable=end_var, width=13)
        end_entry.grid(row=0, column=4, padx=(0, 4), pady=4)
        ttk.Button(
            fields,
            text="Kalender…",
            command=lambda: self._open_calendar(end_var, refresh_analysis=False, parent=dialog),
        ).grid(row=0, column=5, pady=4)

        def continue_to_key() -> None:
            try:
                start_date = date.fromisoformat(start_var.get())
                end_date = date.fromisoformat(end_var.get())
            except ValueError:
                messagebox.showerror(
                    "Vigane kuupäev",
                    "Sisesta kuupäevad kujul AAAA-KK-PP või vali need kalendrist.",
                    parent=dialog,
                )
                return
            if start_date > end_date:
                messagebox.showerror(
                    "Vigane kuupäevavahemik",
                    "Alguskuupäev peab olema lõppkuupäevast varasem või sama.",
                    parent=dialog,
                )
                return
            dialog.destroy()
            self._request_api_key(start_date.isoformat(), end_date.isoformat())

        controls = ttk.Frame(content)
        controls.pack(fill="x", pady=(12, 0))
        ttk.Button(controls, text="Katkesta", command=dialog.destroy).pack(side="right")
        ttk.Button(controls, text="Jätka API võtmega…", command=continue_to_key).pack(side="right", padx=(0, 8))
        start_entry.focus_set()

    def _request_api_key(self, start_date: str, end_date: str) -> None:
        dialog = tk.Toplevel(self)
        dialog.title("Garmin Personal API võti")
        dialog.transient(self)
        dialog.resizable(False, False)
        dialog.grab_set()

        content = ttk.Frame(dialog, padding=14)
        content.pack(fill="both", expand=True)
        ttk.Label(
            content,
            text="Sisesta võti käsitsi või vali tekstifail. Võtit ei salvestata ega kopeerita.",
            wraplength=420,
        ).pack(anchor="w", pady=(0, 8))

        api_key_var = tk.StringVar(value="")
        key_entry = ttk.Entry(content, textvariable=api_key_var, show="*", width=54)
        key_entry.pack(fill="x", pady=(0, 6))
        source_status = tk.StringVar(value="")
        ttk.Label(content, textvariable=source_status, foreground="#555").pack(anchor="w")

        def choose_key_file() -> None:
            selected = filedialog.askopenfilename(
                parent=dialog,
                title="Vali Garmin API võtme tekstifail",
                filetypes=(
                    ("Võtmefailid", "*.txt *.key"),
                    ("Kõik failid", "*.*"),
                ),
            )
            if not selected:
                return
            api_key_var.set("")
            source_status.set("")
            try:
                api_key = _extract_api_key(Path(selected).read_text(encoding="utf-8-sig"))
            except (OSError, UnicodeError, ValueError) as exc:
                messagebox.showerror(
                    "API võtmefaili ei saanud lugeda",
                    f"Valitud faili lugemine ebaõnnestus: {exc}",
                    parent=dialog,
                )
                return
            if not api_key:
                messagebox.showerror(
                    "Tühi API võtmefail",
                    "Valitud fail ei sisalda API võtit.",
                    parent=dialog,
                )
                return
            api_key_var.set(api_key)
            source_status.set("Võti laaditi failist; selle sisu on peidetud.")
            key_entry.focus_set()

        def start_import() -> None:
            api_key = api_key_var.get().strip()
            if not api_key:
                messagebox.showerror(
                    "API võti puudub",
                    "Sisesta API võti või vali võtmefail.",
                    parent=dialog,
                )
                return
            dialog.destroy()
            self._start_api_import(api_key, start_date, end_date)

        controls = ttk.Frame(content)
        controls.pack(fill="x", pady=(12, 0))
        ttk.Button(controls, text="Vali võtmefail…", command=choose_key_file).pack(side="left")
        ttk.Button(controls, text="Katkesta", command=dialog.destroy).pack(side="right")
        ttk.Button(controls, text="Alusta importi", command=start_import).pack(side="right", padx=(0, 8))
        key_entry.focus_set()
        dialog.bind("<Return>", lambda _event: start_import())
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        self.wait_window(dialog)

    def _start_api_import(self, api_key: str, start_date: str, end_date: str) -> None:
        self.api_button.configure(state="disabled")
        self.status.set(f"Kontrollin API võtit ning ühendan Garmin Connectiga: {start_date} kuni {end_date}…")
        self.api_progress_frame.pack(fill="x", before=self.table)
        self.api_progress.configure(mode="indeterminate")
        self.api_progress.start(12)
        self.api_progress_status.set("Kontrollin API võtit ja otsin tegevusi…")
        self.update_idletasks()
        self._api_import_running = True
        self.after(100, self._process_api_import_queue)
        worker = threading.Thread(
            target=self._download_api_files, args=(api_key, start_date, end_date), daemon=True
        )
        worker.start()

    def _process_api_import_queue(self) -> None:
        while True:
            try:
                kind, payload = self._api_import_queue.get_nowait()
            except queue.Empty:
                break
            if kind == "status":
                self.status.set(payload)
                if self.api_progress_frame.winfo_manager():
                    self.api_progress_status.set(payload)
                self.update_idletasks()
            elif kind == "progress":
                stage, done, total, eta, detail = payload
                self._update_api_progress(stage, done, total, eta, detail)
                self.status.set(self.api_progress_status.get())
                self.update_idletasks()
            elif kind == "done":
                self._api_import_running = False
                self._finish_api_import(*payload)
                return
        if self._api_import_running:
            self.after(100, self._process_api_import_queue)

    def _update_api_progress(
        self, stage: str, done: int, total: int, eta: str, detail: str = ""
    ) -> None:
        if not self.api_progress_frame.winfo_manager():
            self.api_progress_frame.pack(fill="x", before=self.table)
        if str(self.api_progress.cget("mode")) == "indeterminate":
            self.api_progress.stop()
            self.api_progress.configure(mode="determinate")
        maximum = max(total, 1)
        percent = min(100, done * 100 / maximum)
        self.api_progress.configure(maximum=maximum, value=min(done, maximum))
        detail_text = f" · {detail}" if detail else ""
        eta_text = f" · umbes {eta} jäänud" if eta else ""
        self.api_progress_status.set(
            f"{stage}: {done}/{total} ({percent:.0f}%){detail_text}{eta_text}"
        )
        self.update_idletasks()

    def _download_api_files(self, api_key: str, start_date: str, end_date: str) -> None:
        paths: list[Path] = []
        failures: list[str] = []
        sensitive_values = [api_key]
        activity_count = 0
        api_key_valid = False
        stage = "Garmin API kliendi laadimine"
        try:
            from garmin_personal_api import GarminPersonalApiClient, PersonalApiAuthenticator

            API_INCOMING_DIR.mkdir(parents=True, exist_ok=True)
            stage = "API võtme kontroll"
            with PersonalApiAuthenticator(bearer_token_cache_file=TOKEN_CACHE) as auth:
                token = auth.obtain_token(api_key)
            sensitive_values.append(token.access_token)
            api_key_valid = True
            self._api_import_queue.put(
                ("status", "API võti on õige. Otsin valitud ajavahemiku jooksutreeninguid…")
            )
            del api_key

            stage = "Garmin Connecti jooksude päring"
            with GarminPersonalApiClient(token.access_token) as client:
                activities: list[dict[str, Any]] = []
                offset = 0
                while True:
                    page = _activity_items(
                        client.search_activities(
                            start=offset,
                            limit=100,
                            start_date=start_date,
                            end_date=end_date,
                            activity_type="running",
                        )
                    )
                    activities.extend(page)
                    if len(page) < 100:
                        break
                    offset += 100

                activity_count = len(activities)
                self._api_import_queue.put(
                    (
                        "status",
                        f"API võti on õige. Leidsin {activity_count} jooksu; "
                        "alustan FIT-failide allalaadimist…",
                    )
                )
                stage = "FIT-failide allalaadimine"
                download_started = time.monotonic()

                def report_download_progress(index: int) -> None:
                    elapsed = max(time.monotonic() - download_started, 0.1)
                    remaining = elapsed * (activity_count - index) / index if index else 0
                    self._api_import_queue.put(
                        (
                            "progress",
                            (
                                "FIT-failide allalaadimine",
                                index,
                                activity_count,
                                _format_eta(remaining),
                                f"{len(paths)} FIT-faili alla laaditud",
                            ),
                        )
                    )

                for index, activity in enumerate(activities, start=1):
                    activity_id = activity.get("activityId")
                    if not activity_id:
                        failures.append("Ühel jooksul puudub API vastuses activityId.")
                        report_download_progress(index)
                        continue
                    try:
                        for retry_number in range(MAX_RATE_LIMIT_RETRIES + 1):
                            try:
                                archive_bytes = client.download_activity(activity_id)
                                break
                            except Exception as exc:
                                wait_seconds = _rate_limit_retry_seconds(exc, retry_number + 1)
                                if wait_seconds is None or retry_number >= MAX_RATE_LIMIT_RETRIES:
                                    raise
                                self._api_import_queue.put(
                                    (
                                        "status",
                                        f"Garmini ajutine kiiruspiirang. Ootan {wait_seconds} s "
                                        f"ja proovin tegevust {index}/{activity_count} uuesti "
                                        f"(katse {retry_number + 1}/{MAX_RATE_LIMIT_RETRIES})…",
                                    )
                                )
                                time.sleep(wait_seconds)
                        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
                            fit_members = [
                                member for member in archive.infolist()
                                if not member.is_dir() and member.filename.casefold().endswith(".fit")
                            ]
                            if not fit_members:
                                failures.append(f"Tegevuse {activity_id} ZIP-is puudub FIT-fail.")
                                report_download_progress(index)
                                continue
                            for member_index, member in enumerate(fit_members, start=1):
                                member_name = PurePosixPath(member.filename.replace("\\", "/")).name
                                member_name = "".join(
                                    "_" if ord(char) < 32 or char in '<>:"/\\|?*' else char
                                    for char in member_name
                                ).strip(" .")
                                if not member_name or member_name in {".", ".."}:
                                    member_name = f"activity-{member_index}.fit"
                                activity_dir = API_INCOMING_DIR / str(activity_id)
                                activity_dir.mkdir(parents=True, exist_ok=True)
                                target = activity_dir / member_name
                                if target.exists():
                                    source_path = Path(member_name)
                                    target = activity_dir / (
                                        f"{source_path.stem}-{member_index}{source_path.suffix}"
                                    )
                                target.write_bytes(archive.read(member))
                                paths.append(target)
                                try:
                                    stat = target.stat()
                                    os.utime(target, (stat.st_atime, _zip_member_mtime(member)))
                                except (OSError, OverflowError, ValueError) as exc:
                                    if len(failures) < 8:
                                        failures.append(
                                            f"ZIP-i muutmisaja säilitamine, tegevus {activity_id}: {exc}"
                                        )
                    except Exception as exc:
                        if len(failures) < 8:
                            failures.append(
                                f"FIT-faili allalaadimine, tegevus {activity_id}: "
                                f"{_redact_secrets(str(exc), sensitive_values)}"
                            )
                    report_download_progress(index)
        except Exception as exc:
            failures.append(f"{stage}: {_redact_secrets(str(exc), sensitive_values)}")
        finally:
            try:
                del api_key
            except UnboundLocalError:
                pass
            self._api_import_queue.put(
                (
                    "done",
                    (paths, activity_count, failures, start_date, end_date, api_key_valid),
                )
            )

    def _finish_api_import(
        self,
        paths: list[Path],
        activity_count: int,
        failures: list[str],
        start_date: str,
        end_date: str,
        api_key_valid: bool,
    ) -> None:
        if paths:
            self._date_defaults_set = True
            self.start_date_var.set(start_date)
            self.end_date_var.set(end_date)
            self.status.set(f"FIT-failid on alla laaditud ({len(paths)}). Lisan neid analüüsi…")
            self._update_api_progress(
                "FIT-failide analüüsi lisamine", 0, len(paths), "", "alustan"
            )
            self.update_idletasks()
            added, skipped, errors, examples = self._import_files(
                paths, progress_label="Lisan FIT-faile analüüsi", show_warning=False
            )
        else:
            added, skipped, errors, examples = 0, 0, 0, []
        shutil.rmtree(API_INCOMING_DIR, ignore_errors=True)

        self._refresh()
        key_status = "API võti oli õige" if api_key_valid else "API võtit ei saanud kinnitada"
        self.status.set(
            f"{key_status}. API import lõpetatud ({start_date} kuni {end_date}): "
            f"{activity_count} jooksu leitud, {len(paths)} FIT-faili alla laaditud, "
            f"{added} jooksu lisatud, {skipped} vahele jäetud, "
            f"{len(failures)} API/allalaadimisviga ja {errors} FIT-lugemisviga."
        )
        if self.api_progress_frame.winfo_manager():
            self.api_progress.stop()
            self.api_progress.configure(mode="determinate", maximum=1, value=1)
            self.api_progress_status.set(
                f"API import lõpetatud · {len(paths)} FIT-faili · "
                f"{added} jooksu lisatud · {len(failures) + errors} viga"
            )
        self.api_button.configure(state="normal")
        if failures or errors:
            detail_parts = [self.status.get()]
            if not api_key_valid:
                detail_parts.append("API võti võib olla vale või ühendus ei võimaldanud seda kinnitada.")
            if failures:
                detail_parts.append("API/allalaadimise vead:\n" + "\n".join(failures[:8]))
            if errors:
                detail_parts.append(
                    f"FIT-failide lugemise vead ({errors}); näited:\n" + "\n".join(examples)
                )
            if not api_key_valid:
                messagebox.showerror("API võtit ei saanud kinnitada", "\n\n".join(detail_parts))
            else:
                messagebox.showwarning("Garmin API impordis tekkis viga", "\n\n".join(detail_parts))
        else:
            messagebox.showinfo("Garmin API import õnnestus", self.status.get())

    def _import_files(
        self,
        paths: list[Path],
        *,
        progress_label: str | None = None,
        show_warning: bool = True,
    ) -> tuple[int, int, int, list[str]]:
        if not paths:
            self.status.set("Valitud asukohast FIT-faile ei leitud.")
            return 0, 0, 0, []
        import_started = time.monotonic()
        added = 0
        skipped = 0
        errors = 0
        examples: list[str] = []
        cache_updates: dict[str, dict[str, Any]] = {}
        for index, source in enumerate(paths, start=1):
            try:
                digest = hashlib.sha256(source.read_bytes()).hexdigest()
                if digest in self.runs:
                    skipped += 1
                    continue
                target = _fit_storage_path(digest, source.name)
                if not target.exists():
                    shutil.copy2(source, target)
                run = decode_run(target)
                if run is None:
                    if source.parent == INCOMING_DIR:
                        diagnostic_dir = ROOT / "data" / "unparsed"
                        diagnostic_dir.mkdir(parents=True, exist_ok=True)
                        diagnostic_path = diagnostic_dir / f"{digest}.fit"
                        if not diagnostic_path.exists():
                            shutil.copy2(source, diagnostic_path)
                    target.unlink(missing_ok=True)
                    skipped += 1
                    continue
                self.runs[run.key] = run
                added += 1
                cache_updates[_cache_path_key(run.path)] = _cache_record(
                    run.path.stat(), "run", run
                )
            except Exception as exc:
                errors += 1
                if len(examples) < 3:
                    examples.append(f"{source.name}: {exc}")
            finally:
                if progress_label and (index == 1 or index % 5 == 0 or index == len(paths)):
                    elapsed = max(time.monotonic() - import_started, 0.1)
                    remaining = elapsed * (len(paths) - index) / index
                    self._update_api_progress(
                        progress_label,
                        index,
                        len(paths),
                        _format_eta(remaining),
                        f"{index} faili töödeldud",
                    )
                    self.status.set(self.api_progress_status.get())
        if cache_updates:
            if progress_label:
                self.status.set("Salvestan dekodeeritud FIT-andmeid vahemällu…")
                self._update_api_progress(
                    progress_label,
                    len(paths),
                    len(paths),
                    "",
                    "salvestan vahemälu",
                )
                self.update_idletasks()
            cache_saved = _save_run_cache_entries(cache_updates)
        else:
            cache_saved = True
        self._refresh()
        self.status.set(
            f"Leitud {len(paths)} FIT-faili; lisatud jooksuna {added}; "
            f"vahele jäetud {skipped}; lugemisvead {errors}."
        )
        if not cache_saved:
            self.status.set(self.status.get() + " Dekodeeritud andmete vahemälu salvestamine ebaõnnestus.")
            messagebox.showwarning(
                "Vahemälu salvestamine ebaõnnestus",
                "Jooksud lisati analüüsi, kuid dekodeeritud andmeid ei saanud vahemällu salvestada. "
                "Järgmisel käivitusel tuleb FIT-failid uuesti dekodeerida.",
            )
        if show_warning and added == 0 and paths:
            details = f"Leiti {len(paths)} FIT-faili, kuid ühtegi jooksu ei lisatud."
            if skipped:
                details += f" {skipped} faili ei tuvastatud jooksuna või nende FIT-struktuuri ei õnnestunud tõlgendada."
            if examples:
                details += "\n\nNäidisviga: " + examples[0]
            details += "\n\nLeitud, kuid tõlgendamata kellafailid on säilitatud kaustas data\\unparsed."
            messagebox.showwarning("FIT-faile ei saanud kuvada", details)
        return added, skipped, errors, examples

    def _refresh(self) -> None:
        self._visible_runs = []
        if self.runs and not self._date_defaults_set and not (
            self.start_date_var.get() or self.end_date_var.get()
        ):
            dates = [run.start.date() for run in self.runs.values()]
            self.start_date_var.set(min(dates).isoformat())
            self.end_date_var.set(max(dates).isoformat())
            self._date_defaults_set = True
        try:
            start_date = date.fromisoformat(self.start_date_var.get()) if self.start_date_var.get() else None
            end_date = date.fromisoformat(self.end_date_var.get()) if self.end_date_var.get() else None
        except ValueError:
            self.status.set("Kuupäev peab olema kujul AAAA-KK-PP või vali see kalendrist.")
            return
        if start_date and end_date and start_date > end_date:
            self.status.set("Alguskuupäev peab olema lõppkuupäevast varasem või sama.")
            return
        try:
            min_pace = _parse_pace(self.min_pace_var.get())
            max_pace = _parse_pace(self.max_pace_var.get())
        except ValueError:
            self.status.set("Tempo sisesta kujul M:SS min/km, näiteks 4:15.")
            return
        if min_pace is not None and max_pace is not None and min_pace > max_pace:
            self.status.set("Kiireima tempo piir peab olema aeglasema tempo piirist väiksem või sama.")
            return
        for row in self.table.get_children():
            self.table.delete(row)
        self._table_sort_values = {}
        active_only = self.run_filter_var.get() == "Ainult aktiivlõikudega"

        def pace_matches(pace: float | None) -> bool:
            return (
                min_pace is None and max_pace is None
                or pace is not None
                and (min_pace is None or pace >= min_pace)
                and (max_pace is None or pace <= max_pace)
            )

        filtered = [
            run for run in self.runs.values()
            if (start_date is None or run.start.date() >= start_date)
            and (end_date is None or run.start.date() <= end_date)
            and (
                bool(_qualifying_work_laps(run, min_pace, max_pace))
                if active_only
                else pace_matches(run.pace_s_per_km)
            )
        ]
        ordered = sorted(filtered, key=lambda run: run.start, reverse=True)
        self._visible_runs = ordered
        self._chart_pace_limits = (min_pace, max_pace)
        self._chart_active_only = active_only
        if active_only:
            visible_columns = (
                "date", "self_rating", "distance", "duration", "active_laps",
                "work_pace", "work_time", "work_distance", "ascent",
            )
            self.table.configure(displaycolumns=visible_columns)
            self.table.heading("active_laps", text="Valitud lõikeid")
            self.table.heading("work_pace", text="Töötempo")
            self.table.heading("work_time", text="Töömin")
            self.table.heading("work_distance", text="Töökilomeetrid")
            self._heading_titles.update(
                active_laps="Valitud lõikeid",
                work_pace="Töötempo",
                work_time="Töömin",
                work_distance="Töökilomeetrid",
            )
        else:
            visible_columns = (
                "date", "self_rating", "distance", "duration", "active_laps", "work_pace", "ascent"
            )
            self.table.configure(displaycolumns=visible_columns)
            self.table.heading("active_laps", text="Aktiivlõike")
            self.table.heading("work_pace", text="Keskmine tempo")
            self._heading_titles.update(active_laps="Aktiivlõike", work_pace="Keskmine tempo")
        if self._active_sort_column not in visible_columns:
            self._active_sort_column = None
            self._active_sort_descending = False
        for run in ordered:
            key = run.key
            if active_only:
                work_laps = _qualifying_work_laps(run, min_pace, max_pace)
                analyzed_pace = (
                    sum(lap[2] for lap in work_laps) / (sum(lap[1] for lap in work_laps) / 1000)
                    if work_laps else None
                )
                lap_count = str(len(work_laps))
                shown_time = f"{sum(lap[2] for lap in work_laps) / 60:.0f} min" if work_laps else "—"
                shown_distance = f"{sum(lap[1] for lap in work_laps) / 1000:.1f} km" if work_laps else "—"
            else:
                work_laps = []
                analyzed_pace = run.pace_s_per_km
                lap_count = str(len(run.active_lap_paces)) if run.active_lap_paces else "—"
                shown_time = _format_duration(run.duration_s)
                shown_distance = f"{run.distance_m / 1000:.1f} km"
            pace_label = _format_pace(analyzed_pace)
            if run.self_rpe is not None:
                rating_sort = (0, run.self_rpe, run.self_feel if run.self_feel is not None else -1)
            elif run.self_feel is not None:
                rating_sort = (1, run.self_feel, 0)
            else:
                rating_sort = None
            self._table_sort_values[key] = {
                "date": run.start,
                "self_rating": rating_sort,
                "distance": run.distance_m,
                "duration": run.duration_s,
                "active_laps": len(work_laps) if active_only else len(run.active_lap_paces) or None,
                "work_pace": analyzed_pace,
                "work_time": sum(lap[2] for lap in work_laps) if active_only else run.duration_s,
                "work_distance": sum(lap[1] for lap in work_laps) if active_only else run.distance_m,
                "ascent": run.ascent_m,
            }
            self.table.insert(
                "",
                "end",
                iid=key,
                values=(
                    run.start.strftime("%Y-%m-%d %H:%M"),
                    _format_self_rating(run),
                    f"{run.distance_m / 1000:.2f} km",
                    _format_duration(run.duration_s),
                    lap_count,
                    pace_label,
                    shown_time,
                    shown_distance,
                    f"{run.ascent_m:.0f} m" if run.ascent_m is not None else "—",
                ),
            )
        if self._active_sort_column is not None:
            self._sort_table(self._active_sort_column, toggle=False)
        self._update_summary(ordered, min_pace, max_pace, self.metric_var.get())

    def _sort_table(self, column: str, *, toggle: bool = True) -> None:
        if column not in self._heading_titles:
            return
        if toggle:
            if self._active_sort_column == column:
                self._active_sort_descending = not self._active_sort_descending
            else:
                self._active_sort_column = column
                self._active_sort_descending = False
        descending = self._active_sort_descending
        item_ids = list(self.table.get_children())
        present = [
            item_id for item_id in item_ids
            if self._table_sort_values.get(item_id, {}).get(column) is not None
        ]
        missing = [
            item_id for item_id in item_ids
            if self._table_sort_values.get(item_id, {}).get(column) is None
        ]
        present.sort(
            key=lambda item_id: self._table_sort_values[item_id][column],
            reverse=descending,
        )
        for index, item_id in enumerate(present + missing):
            self.table.move(item_id, "", index)

        for name, title in self._heading_titles.items():
            if name == column:
                arrow = " ↓" if descending else " ↑"
                title = f"{title}{arrow}"
            self.table.heading(name, text=title)

    def _show_development_view(self) -> None:
        runs = self._visible_runs
        if not runs:
            messagebox.showinfo(
                "Jooksuarengu vaade",
                "Valitud kuupäeva-, jooksu- ja tempofiltritele vastavaid jookse pole.",
            )
            return

        series, grouping = _build_development_series(
            runs,
            self._chart_pace_limits[0],
            self._chart_pace_limits[1],
            self._chart_active_only,
            self.start_date_var.get(),
            self.end_date_var.get(),
        )
        start = min(run.start.date() for run in runs)
        end = max(run.start.date() for run in runs)
        rpe_runs = sum(item["rpe_count"] for item in series)
        pulse_runs = sum(item["pulse_count"] for item in series)
        power_runs = sum(item["power_count"] for item in series)
        pace_description = "valitud aktiivlõikude kaalutud töötempo" if self._chart_active_only else "jooksu keskmine tempo"

        dialog = tk.Toplevel(self)
        dialog.title("Valitud perioodi jooksuarengu vaade")
        dialog.geometry("1120x780")
        dialog.minsize(820, 620)
        ttk.Label(
            dialog,
            text=f"{start:%d.%m.%Y} – {end:%d.%m.%Y} · {len(runs)} jooksu · koondamine: {grouping}",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=14, pady=(12, 2))
        ttk.Label(
            dialog,
            text=(
                f"Tempo: {pace_description}. Iga perioodi tempo on kogu valitud distantsi ja aja suhe. "
                "Vasak telg näitab tempot (kiirem üleval), parem telg pingutust. "
                f"RPE olemas {rpe_runs}/{len(runs)} jooksul; pulsinäit olemas {pulse_runs}/{len(runs)}; "
                f"Power olemas {power_runs}/{len(runs)} jooksul."
            ),
            wraplength=1060,
        ).pack(anchor="w", padx=14, pady=(0, 6))

        notebook = ttk.Notebook(dialog)
        notebook.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        for metric, tab_title in (
            ("RPE", "RPE"),
            ("Pulsisagedus", "Pulsisagedus"),
            ("Power", "Power (W)"),
        ):
            tab = ttk.Frame(notebook)
            notebook.add(tab, text=tab_title)
            chart = tk.Canvas(
                tab,
                height=500,
                background="white",
                highlightthickness=1,
                highlightbackground="#c8c8c8",
            )
            chart.pack(fill="both", expand=True, padx=5, pady=5)
            chart.bind(
                "<Configure>",
                lambda event, metric=metric: _draw_development_chart(
                    event.widget, series, metric, grouping
                ),
            )

    def _update_summary(
        self, runs: list[Run], min_pace: float | None, max_pace: float | None, metric: str
    ) -> None:
        active_only = self.run_filter_var.get() == "Ainult aktiivlõikudega"
        total_km = sum(run.distance_m for run in runs) / 1000
        total_hours = sum(run.duration_s for run in runs) / 3600
        lines = [f"Kokku: {len(runs)} jooksu · {total_km:.1f} km · {total_hours:.1f} tundi"]
        lines.append(f"Jooksufilter: {self.run_filter_var.get()}")
        lines.append(f"Pingutuse mõõdik: {metric}")
        lines.append(
            "Tempovahemik rakendub aktiivlõikudele."
            if active_only
            else "Tempovahemik rakendub kogu jooksu keskmisele tempole."
        )
        if not runs:
            lines.append("Valitud filtritele vastavaid jookse ei leidu.")

        if metric == "Pulsisagedus":
            self._append_heart_rate_summary(lines, runs, min_pace, max_pace, active_only)
        elif metric == "Power":
            self._append_power_summary(lines, runs, min_pace, max_pace, active_only)
        else:
            self._append_rpe_summary(lines, runs, min_pace, max_pace, active_only)

        self.summary.configure(state="normal")
        self.summary.delete("1.0", "end")
        self.summary.insert("1.0", "\n".join(lines))
        self.summary.configure(state="disabled")

    def _append_rpe_summary(
        self, lines: list[str], runs: list[Run], min_pace: float | None, max_pace: float | None, active_only: bool
    ) -> None:
        runs_with_rpe = [run for run in runs if run.self_rpe is not None]
        pace_range = _format_pace_range(min_pace, max_pace)
        work_laps = (
            {run.key: _qualifying_work_laps(run, min_pace, max_pace) for run in runs_with_rpe}
            if active_only else {}
        )
        used_runs = (
            [run for run in runs_with_rpe if work_laps[run.key]]
            if active_only else runs_with_rpe
        )
        lines.append(f"RPE olemas: {len(runs_with_rpe)}/{len(runs)} jooksul; kokkuvõttes kasutatud {len(used_runs)}.")
        if active_only:
            lines.append(f"RPE järgi · aktiivlõikude kaalutud keskmine tempo ({pace_range}):")
        else:
            lines.append(f"RPE järgi · kogu jooksu keskmine tempo ({pace_range}):")

        rpe_values = sorted({run.self_rpe for run in runs_with_rpe})
        for rpe in rpe_values:
            group = [run for run in runs if run.self_rpe == rpe]
            if active_only:
                selected = [run for run in group if work_laps.get(run.key)]
                paces = [
                    sum(lap[2] for lap in work_laps[run.key])
                    / (sum(lap[1] for lap in work_laps[run.key]) / 1000)
                    for run in selected
                ]
                durations = [sum(lap[2] for lap in work_laps[run.key]) for run in selected]
                distances = [sum(lap[1] for lap in work_laps[run.key]) for run in selected]
                detail_label = "aktiivtöö"
            else:
                selected = [run for run in group if run.pace_s_per_km is not None]
                paces = [run.pace_s_per_km for run in selected]
                durations = [run.duration_s for run in selected]
                distances = [run.distance_m for run in selected]
                detail_label = "jooks"
            pace_text = f"{_format_pace(statistics.median(paces))}/km" if paces else "—"
            if paces:
                lines.append(
                    f"  RPE {rpe:g}/10: {len(paces):>3} jooksu · mediaantempo {pace_text} · "
                    f"{detail_label} mediaan {statistics.median(durations) / 60:.0f} min / "
                    f"{statistics.median(distances) / 1000:.1f} km"
                )
            else:
                lines.append(f"  RPE {rpe:g}/10: sobiva tempoga andmeid pole")

        pace_bins: dict[int, dict[str, list[tuple[float, float, float]]]] = {}
        run_by_key = {run.key: run for run in runs_with_rpe}
        for run in runs_with_rpe:
            samples = (
                work_laps.get(run.key, [])
                if active_only
                else [(run.pace_s_per_km, run.distance_m, run.duration_s)]
                if run.pace_s_per_km is not None
                else []
            )
            for pace, distance, duration in samples:
                lower = int(pace // 15) * 15
                pace_bins.setdefault(lower, {}).setdefault(run.key, []).append((pace, distance, duration))
        lines.append(
            "Lõikude tempo kaupa · 15-sekundilised vahemikud:"
            if active_only else "Jooksu keskmise tempo kaupa · 15-sekundilised vahemikud:"
        )
        for lower, grouped_runs in sorted(pace_bins.items()):
            rpes = [run_by_key[key].self_rpe for key in grouped_runs]
            workouts = len(grouped_runs)
            segments = sum(len(values) for values in grouped_runs.values())
            minutes = [sum(sample[2] for sample in samples) / 60 for samples in grouped_runs.values()]
            distance_km = [sum(sample[1] for sample in samples) / 1000 for samples in grouped_runs.values()]
            label = f"{_format_pace(lower)}–{_format_pace(lower + 15)}/km"
            count_label = f"{workouts} treeningut / {segments} lõiku" if active_only else f"{workouts} jooksu"
            lines.append(
                f"  {label}: mediaan-RPE {statistics.median(rpes):g} · {count_label} · "
                f"mediaan {statistics.median(minutes):g} min / {statistics.median(distance_km):g} km"
            )

        feel_values = [run.self_feel for run in runs if run.self_feel is not None]
        if feel_values:
            pace_label = "töölõikude" if active_only else "jooksu keskmise"
            lines.append(f"Enesetunne ja {pace_label} tempo järgi:")
            for feel in sorted(set(feel_values)):
                group = [run for run in runs if run.self_feel == feel]
                rpes = [run.self_rpe for run in group if run.self_rpe is not None]
                if active_only:
                    paces = [
                        sum(lap[2] for lap in work_laps[run.key])
                        / (sum(lap[1] for lap in work_laps[run.key]) / 1000)
                        for run in group if work_laps.get(run.key)
                    ]
                else:
                    paces = [run.pace_s_per_km for run in group if run.pace_s_per_km is not None]
                rpe_text = f"{statistics.median(rpes):g}/10" if rpes else "—"
                pace_text = f"{_format_pace(statistics.mean(paces))}/km" if paces else "—"
                lines.append(
                    f"  tunne {feel:g}/100: {len(group):>3} jooksu · mediaan-RPE {rpe_text} · tempo {pace_text}"
                )

    def _append_heart_rate_summary(
        self, lines: list[str], runs: list[Run], min_pace: float | None, max_pace: float | None,
        active_only: bool,
    ) -> None:
        samples: list[tuple[str, float, float, float, float]] = []
        candidate_runs = (
            [run for run in runs if _qualifying_work_laps(run, min_pace, max_pace)]
            if active_only else runs
        )
        for run in candidate_runs:
            if active_only:
                for pace, distance, duration, heart_rate in _qualifying_work_laps_with_heart_rate(
                    run, min_pace, max_pace
                ):
                    if heart_rate is not None:
                        samples.append((run.key, pace, distance, duration, heart_rate))
            elif run.average_heart_rate is not None and run.pace_s_per_km is not None:
                samples.append(
                    (run.key, run.pace_s_per_km, run.distance_m, run.duration_s, run.average_heart_rate)
                )

        measured_run_keys = {sample[0] for sample in samples}
        if active_only:
            lap_count = len(samples)
            lines.append(
                f"Keskmine pulss olemas {len(measured_run_keys)}/{len(candidate_runs)} aktiivlõikudega jooksul "
                f"({lap_count} valitud lõiku kasutusel). Puuduvad pulsinäidud jäetakse välja."
            )
            observation_label = "aktiivlõigu"
        else:
            lines.append(
                f"Keskmine pulss olemas {len(measured_run_keys)}/{len(runs)} jooksul. "
                "Puuduvad pulsinäidud jäetakse välja."
            )
            observation_label = "jooksu"

        if not samples:
            lines.append("Valitud vahemikus ei ole analüüsiks vajalikke pulsiväärtusi.")
            return

        lines.append("Pulsivahemike järgi · 5 lööki/min rühmad:")
        pulse_bins: dict[int, list[tuple[str, float, float, float, float]]] = {}
        for sample in samples:
            lower = int(sample[4] // 5) * 5
            pulse_bins.setdefault(lower, []).append(sample)
        for lower, grouped in sorted(pulse_bins.items()):
            pace_text = _format_pace(statistics.median(sample[1] for sample in grouped))
            workouts = len({sample[0] for sample in grouped})
            duration_text = statistics.median(sample[3] for sample in grouped) / 60
            distance_text = statistics.median(sample[2] for sample in grouped) / 1000
            lines.append(
                f"  {lower}–{lower + 4} bpm: mediaantempo {pace_text}/km · {workouts} jooksu / "
                f"{len(grouped)} {observation_label} · mediaan {duration_text:g} min / {distance_text:g} km"
            )

        lines.append("Tempovahemike järgi · 15-sekundilised rühmad:")
        pace_bins: dict[int, list[tuple[str, float, float, float, float]]] = {}
        for sample in samples:
            lower = int(sample[1] // 15) * 15
            pace_bins.setdefault(lower, []).append(sample)
        for lower, grouped in sorted(pace_bins.items()):
            pulse_text = statistics.median(sample[4] for sample in grouped)
            workouts = len({sample[0] for sample in grouped})
            label = f"{_format_pace(lower)}–{_format_pace(lower + 15)}/km"
            lines.append(
                f"  {label}: mediaanpulss {pulse_text:g} bpm · {workouts} jooksu / "
                f"{len(grouped)} {observation_label}"
            )

    def _append_power_summary(
        self,
        lines: list[str],
        runs: list[Run],
        min_pace: float | None,
        max_pace: float | None,
        active_only: bool,
    ) -> None:
        samples: list[tuple[str, float, float, float, float]] = []
        candidate_runs = (
            [run for run in runs if _qualifying_work_laps(run, min_pace, max_pace)]
            if active_only else runs
        )
        for run in candidate_runs:
            if active_only:
                for pace, distance, duration, power in _qualifying_work_laps_with_power(
                    run, min_pace, max_pace
                ):
                    if power is not None:
                        samples.append((run.key, pace, distance, duration, power))
            elif run.average_power is not None and run.pace_s_per_km is not None:
                samples.append(
                    (run.key, run.pace_s_per_km, run.distance_m, run.duration_s, run.average_power)
                )

        measured_run_keys = {sample[0] for sample in samples}
        observation_label = "aktiivlõiku" if active_only else "jooksu"
        if active_only:
            lines.append(
                f"Power olemas {len(measured_run_keys)}/{len(candidate_runs)} aktiivlõikudega jooksul "
                f"({len(samples)} valitud lõiku kasutusel). Puuduvad või nullnäidud jäetakse välja."
            )
        else:
            lines.append(
                f"Power olemas {len(measured_run_keys)}/{len(runs)} jooksul. "
                "Puuduvad või nullnäidud jäetakse välja."
            )
        if not samples:
            lines.append("Valitud vahemikus pole analüüsiks võimsusandmeid.")
            return

        power_bins: dict[int, list[tuple[str, float, float, float, float]]] = {}
        for sample in samples:
            lower = int(sample[4] // 25) * 25
            power_bins.setdefault(lower, []).append(sample)
        lines.append("Võimsuse järgi · 25 W vahemikud:")
        for lower, grouped in sorted(power_bins.items()):
            pace_text = _format_pace(statistics.median(sample[1] for sample in grouped))
            workouts = len({sample[0] for sample in grouped})
            lines.append(
                f"  {lower}–{lower + 24} W: mediaantempo {pace_text}/km · "
                f"{workouts} jooksu / {len(grouped)} {observation_label}"
            )

        pace_bins: dict[int, list[tuple[str, float, float, float, float]]] = {}
        for sample in samples:
            lower = int(sample[1] // 15) * 15
            pace_bins.setdefault(lower, []).append(sample)
        lines.append("Tempovahemike järgi · 15-sekundilised rühmad:")
        for lower, grouped in sorted(pace_bins.items()):
            power_text = statistics.median(sample[4] for sample in grouped)
            workouts = len({sample[0] for sample in grouped})
            label = f"{_format_pace(lower)}–{_format_pace(lower + 15)}/km"
            lines.append(
                f"  {label}: mediaan-Power {power_text:g} W · {workouts} jooksu / "
                f"{len(grouped)} {observation_label}"
            )


def _build_development_series(
    runs: list[Run],
    min_pace: float | None,
    max_pace: float | None,
    active_only: bool,
    start_text: str,
    end_text: str,
) -> tuple[list[dict[str, Any]], str]:
    dates = [run.start.date() for run in runs]
    start = date.fromisoformat(start_text) if start_text else min(dates)
    end = date.fromisoformat(end_text) if end_text else max(dates)
    span_days = max(1, (end - start).days + 1)
    if span_days <= 21:
        grouping = "päev"
        period_start = lambda value: value
    elif span_days <= 150:
        grouping = "nädal"
        period_start = lambda value: value - timedelta(days=value.weekday())
    else:
        grouping = "kuu"
        period_start = lambda value: value.replace(day=1)

    first_period = period_start(start)
    last_period = period_start(end)
    periods: list[date] = []
    cursor = first_period
    while cursor <= last_period:
        periods.append(cursor)
        if grouping == "päev":
            cursor += timedelta(days=1)
        elif grouping == "nädal":
            cursor += timedelta(days=7)
        else:
            cursor = cursor.replace(day=calendar.monthrange(cursor.year, cursor.month)[1]) + timedelta(days=1)

    buckets: dict[date, dict[str, Any]] = {}
    for run in runs:
        if active_only:
            laps = _qualifying_work_laps(run, min_pace, max_pace)
            if not laps:
                continue
            distance = sum(lap[1] for lap in laps)
            duration = sum(lap[2] for lap in laps)
            pulse_laps = _qualifying_work_laps_with_heart_rate(run, min_pace, max_pace)
            pulse_values = [
                (heart_rate, lap_duration)
                for _pace, _distance, lap_duration, heart_rate in pulse_laps
                if heart_rate is not None and lap_duration > 0
            ]
            power_laps = _qualifying_work_laps_with_power(run, min_pace, max_pace)
            power_values = [
                (power, lap_duration)
                for _pace, _distance, lap_duration, power in power_laps
                if power is not None and lap_duration > 0
            ]
        else:
            distance = run.distance_m
            duration = run.duration_s
            pulse_values = (
                [(run.average_heart_rate, duration)]
                if run.average_heart_rate is not None and duration > 0
                else []
            )
            power_values = (
                [(run.average_power, duration)]
                if run.average_power is not None and duration > 0
                else []
            )
        if distance <= 0 or duration <= 0:
            continue

        period = period_start(run.start.date())
        bucket = buckets.setdefault(
            period,
            {
                "distance": 0.0,
                "duration": 0.0,
                "runs": {},
                "rpe": [],
                "pulse_weight": 0.0,
                "pulse_duration": 0.0,
                "power_weight": 0.0,
                "power_duration": 0.0,
            },
        )
        bucket["distance"] += distance
        bucket["duration"] += duration
        record = {
            "rpe": run.self_rpe,
            "pulse_weight": sum(hr * seconds for hr, seconds in pulse_values),
            "pulse_duration": sum(seconds for _hr, seconds in pulse_values),
            "power_weight": sum(power * seconds for power, seconds in power_values),
            "power_duration": sum(seconds for _power, seconds in power_values),
        }
        bucket["runs"][run.key] = record
        if run.self_rpe is not None:
            bucket["rpe"].append(run.self_rpe)
        bucket["pulse_weight"] += record["pulse_weight"]
        bucket["pulse_duration"] += record["pulse_duration"]
        bucket["power_weight"] += record["power_weight"]
        bucket["power_duration"] += record["power_duration"]

    series = []
    for period in periods:
        bucket = buckets.get(period, {})
        run_records = bucket.get("runs", {}).values()
        pulse_count = sum(1 for item in run_records if item["pulse_duration"] > 0)
        power_count = sum(1 for item in bucket.get("runs", {}).values() if item["power_duration"] > 0)
        pulse = (
            bucket.get("pulse_weight", 0.0) / bucket.get("pulse_duration", 0.0)
            if bucket.get("pulse_duration", 0.0) > 0
            else None
        )
        power = (
            bucket.get("power_weight", 0.0) / bucket.get("power_duration", 0.0)
            if bucket.get("power_duration", 0.0) > 0
            else None
        )
        rpes = bucket.get("rpe", [])
        distance = bucket.get("distance", 0.0)
        duration = bucket.get("duration", 0.0)
        series.append(
            {
                "period": period,
                "pace": duration / (distance / 1000) if distance > 0 and duration > 0 else None,
                "rpe": statistics.median(rpes) if rpes else None,
                "rpe_count": len(rpes),
                "pulse": pulse,
                "pulse_count": pulse_count,
                "power": power,
                "power_count": power_count,
                "run_count": len(bucket.get("runs", {})),
            }
        )
    return series, grouping


def _draw_development_chart(
    canvas: tk.Canvas,
    series: list[dict[str, Any]],
    metric: str,
    grouping: str,
) -> None:
    canvas.delete("all")
    width = max(canvas.winfo_width(), 360)
    height = max(canvas.winfo_height(), 220)
    left, right, top, bottom = 72, width - 72, 58, height - 48
    metric_key = {"RPE": "rpe", "Pulsisagedus": "pulse", "Power": "power"}[metric]
    metric_color = "#2674b8"
    pace_color = "#2d7d46"
    metric_name = {
        "RPE": "RPE (0–10)",
        "Pulsisagedus": "Pulss (l/min)",
        "Power": "Power (W)",
    }[metric]

    canvas.create_text(left, 15, anchor="w", text=f"Tempo ja {metric_name} aja jooksul", font=("Segoe UI", 11, "bold"))
    canvas.create_line(left + 8, 34, left + 34, 34, fill=pace_color, width=2)
    canvas.create_text(left + 40, 34, anchor="w", text="Tempo (vasak telg)", font=("Segoe UI", 9))
    canvas.create_line(left + 190, 34, left + 216, 34, fill=metric_color, width=2)
    canvas.create_text(left + 222, 34, anchor="w", text=f"{metric_name} (parem telg)", font=("Segoe UI", 9))
    canvas.create_text(left, 48, anchor="w", text="Tempo min/km · kiirem on üleval", fill="#555", font=("Segoe UI", 8))
    canvas.create_text(right, 48, anchor="e", text=metric_name, fill="#555", font=("Segoe UI", 8))
    effort_count_label = {"RPE": "RPE-ga", "Pulsisagedus": "pulsiga", "Power": "Poweriga"}[metric]
    canvas.create_text(
        (left + right) / 2,
        height - 4,
        text=f"Perioodi all: jooksude arv / {effort_count_label} jooksude arv",
        fill="#777",
        font=("Segoe UI", 7),
    )

    if not series:
        canvas.create_text(width / 2, height / 2, text="Valitud filtritele sobivaid andmeid pole.", fill="#666")
        return

    paces = [item["pace"] for item in series if item["pace"] is not None]
    if not paces:
        canvas.create_text(width / 2, height / 2, text="Tempoväärtusi pole.", fill="#666")
        return
    pace_low = min(paces)
    pace_high = max(paces)
    if pace_high - pace_low < 15:
        center = (pace_low + pace_high) / 2
        pace_low, pace_high = center - 15, center + 15
    else:
        padding = (pace_high - pace_low) * 0.08
        pace_low -= padding
        pace_high += padding

    metric_values = [item[metric_key] for item in series if item[metric_key] is not None]
    if metric == "RPE":
        metric_low, metric_high = 0.0, 10.0
    elif metric_values:
        tick_size = 25 if metric == "Power" else 5
        minimum_span = 100 if metric == "Power" else 20
        metric_low = max(0, float((int(min(metric_values) // tick_size) * tick_size)))
        metric_high = float((int(max(metric_values) // tick_size) + 1) * tick_size)
        if metric_high - metric_low < minimum_span:
            midpoint = (metric_low + metric_high) / 2
            metric_low = max(0, midpoint - minimum_span / 2)
            metric_high = midpoint + minimum_span / 2
    else:
        metric_low, metric_high = 80.0, 200.0

    plot_height = bottom - top
    plot_width = right - left
    pace_points: list[tuple[float, float] | None] = []
    metric_points: list[tuple[float, float] | None] = []
    for index, item in enumerate(series):
        x = left + (plot_width / 2 if len(series) == 1 else plot_width * index / (len(series) - 1))
        pace = item["pace"]
        pace_y = top + (pace - pace_low) / (pace_high - pace_low) * plot_height if pace is not None else None
        value = item[metric_key]
        metric_y = (
            bottom - (value - metric_low) / (metric_high - metric_low) * plot_height
            if value is not None and metric_high > metric_low
            else None
        )
        pace_points.append((x, pace_y) if pace_y is not None else None)
        metric_points.append((x, metric_y) if metric_y is not None else None)

    for tick in range(5):
        fraction = tick / 4
        y = top + fraction * plot_height
        pace_value = pace_low + fraction * (pace_high - pace_low)
        metric_value = metric_high - fraction * (metric_high - metric_low)
        canvas.create_line(left, y, right, y, fill="#e6e6e6")
        canvas.create_text(left - 8, y, anchor="e", text=_format_pace(pace_value), fill="#555", font=("Segoe UI", 8))
        metric_label = f"{metric_value:.1f}" if metric == "RPE" else f"{metric_value:.0f}"
        canvas.create_text(right + 8, y, anchor="w", text=metric_label, fill="#555", font=("Segoe UI", 8))
    canvas.create_line(left, top, left, bottom, fill="#777")
    canvas.create_line(right, top, right, bottom, fill="#777")
    canvas.create_line(left, bottom, right, bottom, fill="#777")

    for points, color in ((pace_points, pace_color), (metric_points, metric_color)):
        for index in range(len(points) - 1):
            if points[index] is not None and points[index + 1] is not None:
                canvas.create_line(*points[index], *points[index + 1], fill=color, width=2)
        for point in points:
            if point is not None:
                x, y = point
                canvas.create_oval(x - 3.5, y - 3.5, x + 3.5, y + 3.5, fill=color, outline="white", width=1)

    label_step = max(1, (len(series) + 7) // 8)
    label_indices = set(range(0, len(series), label_step)) | {len(series) - 1}
    for index, item in enumerate(series):
        x = left + (plot_width / 2 if len(series) == 1 else plot_width * index / (len(series) - 1))
        if index in label_indices:
            period = item["period"]
            if grouping == "päev":
                label = period.strftime("%d.%m")
            elif grouping == "nädal":
                label = period.strftime("%d.%m")
            else:
                label = period.strftime("%m.%Y")
            canvas.create_text(x, bottom + 12, text=label, anchor="n", fill="#555", font=("Segoe UI", 8))
        effort_count = {
            "RPE": item["rpe_count"],
            "Pulsisagedus": item["pulse_count"],
            "Power": item["power_count"],
        }[metric]
        canvas.create_text(
            x,
            bottom + 28,
            text=f"{item['run_count']}/{effort_count}",
            anchor="n",
            fill="#777",
            font=("Segoe UI", 7),
        )

    if not metric_values:
        note = {
            "RPE": "Valitud perioodil puuduvad RPE väärtused.",
            "Pulsisagedus": "Valitud perioodil puuduvad usaldusväärsed pulsiväärtused.",
            "Power": "Valitud perioodil puuduvad Poweri väärtused.",
        }[metric]
        canvas.create_text((left + right) / 2, top + 12, text=note, fill=metric_color, font=("Segoe UI", 9))


def _format_self_rating(run: Run) -> str:
    parts = []
    if run.self_rpe is not None:
        parts.append(f"RPE {run.self_rpe:g}/10")
    if run.self_feel is not None:
        parts.append(f"tunne {run.self_feel:g}/100")
    return " · ".join(parts) if parts else "Hinnang - märkimata"


def _format_duration(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def _format_pace(seconds_per_km: float | None) -> str:
    if seconds_per_km is None or seconds_per_km <= 0:
        return "—"
    total = int(round(seconds_per_km))
    return f"{total // 60}:{total % 60:02d}"


def _parse_pace(value: str) -> float | None:
    value = value.strip()
    if not value:
        return None
    parts = value.split(":")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise ValueError("Tempo peab olema kujul M:SS.")
    minutes, seconds = map(int, parts)
    if seconds >= 60:
        raise ValueError("Tempo sekundid peavad jääma vahemikku 00–59.")
    if minutes == 0 and seconds == 0:
        raise ValueError("Tempo peab olema nullist suurem.")
    return float(minutes * 60 + seconds)


def _format_pace_range(min_pace: float | None, max_pace: float | None) -> str:
    if min_pace is None and max_pace is None:
        return "kõik tempod"
    if min_pace is None:
        return f"kuni {_format_pace(max_pace)}/km"
    if max_pace is None:
        return f"alates {_format_pace(min_pace)}/km"
    return f"{_format_pace(min_pace)}–{_format_pace(max_pace)}/km"


if __name__ == "__main__":
    app = RunAnalyzer()
    app.mainloop()
