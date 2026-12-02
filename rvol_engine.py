RVOL_LOOKBACKS = (20, 60, 120, 200)
MAX_RVOL_LOOKBACK = 200

def calculate_interval_rvol(sessions, current_date, current_time):
    """Diagnostic only: compare two consecutive three-bar windows."""
    from datetime import datetime, timedelta

    result = {
        "interval_rvol": None,
        "previous_interval_rvol": None,
        "interval_rvol_change": None,
        "interval_comparable_sessions": 0,
    }

    end = datetime.strptime(current_time, "%H:%M")

    times = [
        (end - timedelta(minutes=5 * i)).strftime("%H:%M")
        for i in range(6)
    ]

    if end.hour * 60 + end.minute < 25:
        return result

    def windows(session):
        values = {}

        for bar in session:
            if bar["time"] in times:
                if bar["time"] in values:
                    return None

                values[bar["time"]] = bar["volume"]

        if any(t not in values for t in times):
            return None

        if any(
            not isinstance(v, (int, float))
            or not 0 <= v < float("inf")
            for v in values.values()
        ):
            return None

        return (
            sum(values[t] for t in times[:3]),
            sum(values[t] for t in times[3:])
        )

    current = windows(sessions.get(current_date, []))

    if current is None:
        return result

    history = []

    for date in sorted(sessions, reverse=True):
        if date >= current_date:
            continue

        pair = windows(sessions[date])

        if pair is not None:
            history.append(pair)

        if len(history) == MAX_RVOL_LOOKBACK:
            break

    result["interval_comparable_sessions"] = len(history)

    if len(history) < MAX_RVOL_LOOKBACK:
        return result

    averages = [
        sum(
            sum(pair[i] for pair in history[:n]) / n
            for n in RVOL_LOOKBACKS
        ) / len(RVOL_LOOKBACKS)
        for i in range(2)
    ]

    if min(averages) <= 0:
        return result

    recent, previous = [
        current[i] / averages[i]
        for i in range(2)
    ]

    result.update(
        interval_rvol=recent,
        previous_interval_rvol=previous,
        interval_rvol_change=recent - previous
    )

    return result


def calculate_rvol(bars, *, interval_diagnostics=False):
    """
    Calculate IAL Composite RVOL using cumulative same-time volume
    across 20, 60, 120, and 200 prior trading sessions.
    """

    if not bars:
        return {
            "volume": "NORMAL",
            "rvol": 0,
            "participation_pct": 0,
            "current_time": "N/A",
            "current_cumulative_volume": 0,
            "avg_20": 0,
            "avg_60": 0,
            "avg_120": 0,
            "avg_200": 0,
            "composite_average": 0,
            "comparable_sessions": 0,
        }

    current_bar = bars[-1]
    current_timestamp = current_bar["timestamp"]
    current_date = current_timestamp.split(" ")[0]
    current_time = current_timestamp.split(" ")[1][:5]

    # ==================================================
    # GROUP BARS BY TRADING SESSION
    # ==================================================

    sessions = {}

    for bar in bars:
        timestamp = bar["timestamp"]
        bar_date = timestamp.split(" ")[0]
        bar_time = timestamp.split(" ")[1][:5]

        if bar_date not in sessions:
            sessions[bar_date] = []

        sessions[bar_date].append(
            {
                "time": bar_time,
                "volume": bar["volume"],
            }
        )

    # ==================================================
    # CURRENT SAME-TIME CUMULATIVE VOLUME
    # ==================================================

    current_cumulative_volume = 0

    for bar in sessions.get(current_date, []):
        if bar["time"] <= current_time:
            current_cumulative_volume += bar["volume"]

    # ==================================================
    # HISTORICAL SAME-TIME CUMULATIVE VOLUME
    # ==================================================

    historical_session_dates = sorted(
        [
            session_date
            for session_date in sessions.keys()
            if session_date < current_date
        ],
        reverse=True,
    )

    historical_cumulative_volumes = []

    for session_date in historical_session_dates:
        cumulative_volume = 0

        for bar in sessions[session_date]:
            if bar["time"] <= current_time:
                cumulative_volume += bar["volume"]

        if cumulative_volume > 0:
            historical_cumulative_volumes.append(
                cumulative_volume
            )

        if (
            len(historical_cumulative_volumes)
            >= MAX_RVOL_LOOKBACK
        ):
            break

    comparable_sessions = len(
        historical_cumulative_volumes
    )

    # ==================================================
    # FAIL CLOSED
    # ==================================================

    if comparable_sessions < MAX_RVOL_LOOKBACK:
        avg_20 = 0
        avg_60 = 0
        avg_120 = 0
        avg_200 = 0
        composite_average = 0
        rvol = 0
        participation_pct = 0

    else:
        avg_20 = (
            sum(historical_cumulative_volumes[:20])
            / 20
        )

        avg_60 = (
            sum(historical_cumulative_volumes[:60])
            / 60
        )

        avg_120 = (
            sum(historical_cumulative_volumes[:120])
            / 120
        )

        avg_200 = (
            sum(historical_cumulative_volumes[:200])
            / 200
        )

        composite_average = (
            avg_20
            + avg_60
            + avg_120
            + avg_200
        ) / 4

        rvol = (
            0
            if composite_average == 0
            else (
                current_cumulative_volume
                / composite_average
            )
        )

        participation_pct = (
            (rvol - 1) * 100
            if rvol > 0
            else 0
        )

    # ==================================================
    # PARTICIPATION CLASSIFICATION
    # ==================================================

    volume = (
        "EXTREME"
        if rvol >= 7.00
        else "SIGNIFICANT EXPANSION"
        if rvol >= 5.00
        else "EXPANDED"
        if rvol >= 4.00
        else "SLIGHTLY ELEVATED"
        if rvol >= 2.50
        else "NORMAL"
    )

    # ==================================================
    # RVOL DIAGNOSTIC
    # ==================================================

    print(
        f"COMPOSITE RVOL | "
        f"TIME {current_time} | "
        f"CURRENT {int(current_cumulative_volume)} | "
        f"20D {int(avg_20)} | "
        f"60D {int(avg_60)} | "
        f"120D {int(avg_120)} | "
        f"200D {int(avg_200)} | "
        f"COMPOSITE {int(composite_average)} | "
        f"RVOL {rvol:.2f} | "
        f"PART {participation_pct:+.0f}%"
    )

    result = {
        "volume": volume,
        "rvol": rvol,
        "participation_pct": participation_pct,
        "current_time": current_time,
        "current_cumulative_volume": current_cumulative_volume,
        "avg_20": avg_20,
        "avg_60": avg_60,
        "avg_120": avg_120,
        "avg_200": avg_200,
        "composite_average": composite_average,
        "comparable_sessions": comparable_sessions,
    }

    if interval_diagnostics:
        interval = calculate_interval_rvol(
            sessions,
            current_date,
            current_time
        )

        result.update(interval)

        recent = interval["interval_rvol"]
        previous = interval["previous_interval_rvol"]

        if recent is not None:
            print(
                f"INTERVAL RVOL | {current_timestamp} | "
                f"RECENT {recent:.2f} | "
                f"PREVIOUS {previous:.2f} | "
                f"CHANGE {recent - previous:+.2f}"
            )

        else:
            print(
                f"INTERVAL RVOL | "
                f"{current_timestamp} | NOT READY"
            )

    return result
