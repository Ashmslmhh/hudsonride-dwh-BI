"""Seluruh query dashboard. Setiap fungsi mengembalikan (sql, params) dan hanya membaca schema mart.

Modul ini tidak bergantung pada Streamlit sehingga query dapat diuji langsung ke database.
"""
from dataclasses import dataclass, field
from datetime import date

USERS = ['member', 'casual']
BIKES = ['Classic', 'Electric']
DAYS = ['Weekday', 'Weekend', 'Holiday']


@dataclass(frozen=True)
class Filters:
    start: date
    end: date
    users: tuple = tuple(USERS)
    bikes: tuple = tuple(BIKES)
    days: tuple = tuple(DAYS)

    def p(self, **extra):
        base = {'start': self.start, 'end': self.end, 'users': list(self.users),
                'bikes': list(self.bikes), 'days': list(self.days)}
        base.update(extra)
        return base


def _user_col(users, both, member, casual):
    """Kolom jumlah perjalanan sesuai filter tipe pengguna pada tabel yang memisah member/casual."""
    users = set(users)
    if users >= {'member', 'casual'}:
        return both
    if users == {'member'}:
        return member
    if users == {'casual'}:
        return casual
    return '0'


def dep(f):
    return _user_col(f.users, 'departures', 'member_departures', 'casual_departures')


def wtrips(f):
    return _user_col(f.users, 'trips', 'member_trips', 'casual_trips')


def rtrips(f):
    return _user_col(f.users, 'trips', 'member_trips', 'casual_trips')


TRIP_WHERE = ('full_date BETWEEN :start AND :end AND user_type = ANY(:users) '
              'AND bike_type = ANY(:bikes) AND day_type = ANY(:days)')
TRIP_WHERE_NODAY = ('full_date BETWEEN :start AND :end AND user_type = ANY(:users) '
                    'AND bike_type = ANY(:bikes)')
SH_WHERE = 'full_date BETWEEN :start AND :end AND day_type = ANY(:days)'
CITY = ' AND (cardinality(CAST(:cities AS text[])) = 0 OR city = ANY(CAST(:cities AS text[])))'


# ------------------------------------------------------------------ umum
def data_range():
    return ('SELECT min(full_date) AS start, max(full_date) AS end FROM mart.trip_daily', {})


def freshness():
    return ("SELECT batch_id, finished_at, run_mode FROM mart.etl_run_history "
            "WHERE status LIKE 'SUCCESS%' AND run_mode IN ('full', 'incremental') "
            "ORDER BY finished_at DESC NULLS LAST LIMIT 1", {})


def cities():
    return ('SELECT DISTINCT city FROM mart.station ORDER BY city', {})


# ------------------------------------------------------------------ Ringkasan Eksekutif
def trip_kpi(f):
    return (f"""SELECT COALESCE(sum(trips), 0) AS trips, COALESCE(sum(revenue), 0) AS revenue,
                       count(DISTINCT full_date) AS days,
                       COALESCE(sum(trips) FILTER (WHERE user_type = 'member'), 0) AS member_trips,
                       COALESCE(sum(trips) FILTER (WHERE user_type = 'casual'), 0) AS casual_trips,
                       COALESCE(sum(revenue) FILTER (WHERE user_type = 'member'), 0) AS member_revenue,
                       COALESCE(sum(revenue) FILTER (WHERE user_type = 'casual'), 0) AS casual_revenue
                FROM mart.trip_daily WHERE {TRIP_WHERE}""", f.p())


def station_balance(f, cities=()):
    return (f"""SELECT count(*) AS active, count(*) FILTER (WHERE net_flow < 0) AS deficit,
                       count(*) FILTER (WHERE net_flow > 0) AS surplus
                FROM (SELECT station_id, sum(net_flow) AS net_flow
                      FROM mart.station_hourly WHERE {SH_WHERE}{CITY} GROUP BY station_id) s""",
            f.p(cities=list(cities)))


def trend_month(f):
    return (f"""SELECT year_month, sum(trips) AS trips, sum(revenue) AS revenue, count(DISTINCT full_date) AS days
                FROM mart.trip_daily WHERE {TRIP_WHERE} GROUP BY year_month ORDER BY year_month""", f.p())


def trend_day(f, year_month):
    return (f"""SELECT full_date, day_type, sum(trips) AS trips, sum(revenue) AS revenue
                FROM mart.trip_daily WHERE {TRIP_WHERE} AND year_month = :ym
                GROUP BY full_date, day_type ORDER BY full_date""", f.p(ym=year_month))


def trend_hour(f, day):
    return (f"""SELECT g.hour, COALESCE(s.trips, 0) AS trips
                FROM generate_series(0, 23) AS g(hour)
                LEFT JOIN (SELECT hour, sum({dep(f)}) AS trips FROM mart.station_hourly
                           WHERE full_date = :day GROUP BY hour) s ON s.hour = g.hour
                ORDER BY g.hour""", {'day': day})


def by_day_type(f):
    """Rata-rata perjalanan per hari menurut jenis hari (filter jenis hari sengaja tidak dipakai)."""
    return (f"""SELECT day_type, sum(trips) AS trips, count(DISTINCT full_date) AS days,
                       round(CAST(sum(trips) AS numeric) / NULLIF(count(DISTINCT full_date), 0), 1) AS avg_per_day
                FROM mart.trip_daily WHERE {TRIP_WHERE_NODAY}
                GROUP BY day_type""", f.p())


def top_stations(f, n=10, cities=()):
    return (f"""SELECT station_id, station_name, city, sum({dep(f)}) AS departures
                FROM mart.station_hourly WHERE {SH_WHERE}{CITY}
                GROUP BY station_id, station_name, city
                ORDER BY departures DESC LIMIT :n""", f.p(n=n, cities=list(cities)))


def weather_summary(f, conditions=(), hour_from=0, hour_to=23):
    cond = (' AND weather_condition = ANY(CAST(:conds AS text[]))' if conditions else '')
    return (f"""SELECT weather_condition, count(*) AS hours, sum({wtrips(f)}) AS trips,
                       round(avg({wtrips(f)}), 1) AS per_hour
                FROM mart.weather_hourly
                WHERE full_date BETWEEN :start AND :end AND day_type = ANY(:days)
                  AND hour BETWEEN :h0 AND :h1{cond}
                GROUP BY weather_condition ORDER BY per_hour DESC""",
            f.p(h0=hour_from, h1=hour_to, conds=list(conditions)))


# ------------------------------------------------------------------ Permintaan & Stasiun
def station_flow(f, cities=()):
    return (f"""SELECT station_id, station_name, city, latitude, longitude,
                       sum(departures) AS departures, sum(arrivals) AS arrivals, sum(net_flow) AS net_flow
                FROM mart.station_hourly WHERE {SH_WHERE}{CITY}
                GROUP BY station_id, station_name, city, latitude, longitude""",
            f.p(cities=list(cities)))


def heatmap(f, cities=()):
    return (f"""SELECT day_name, hour, sum({dep(f)}) AS trips, count(DISTINCT full_date) AS days
                FROM mart.station_hourly WHERE {SH_WHERE}{CITY}
                GROUP BY day_name, hour""", f.p(cities=list(cities)))


def heatmap_days(f):
    """Jumlah tanggal per nama hari pada periode dan jenis hari terpilih (pembagi rata-rata heatmap)."""
    return ("""SELECT day_name, count(DISTINCT full_date) AS days FROM mart.trip_daily
               WHERE full_date BETWEEN :start AND :end AND day_type = ANY(:days)
               GROUP BY day_name""", f.p())


def station_profile(f, station_id):
    return (f"""SELECT g.hour, COALESCE(s.departures, 0) AS departures, COALESCE(s.arrivals, 0) AS arrivals
                FROM generate_series(0, 23) AS g(hour)
                LEFT JOIN (SELECT hour, sum(departures) AS departures, sum(arrivals) AS arrivals
                           FROM mart.station_hourly WHERE {SH_WHERE} AND station_id = :sid
                           GROUP BY hour) s ON s.hour = g.hour
                ORDER BY g.hour""", f.p(sid=station_id))


# ------------------------------------------------------------------ Cuaca & Kalender
def weather_hours(f, conditions=(), hour_from=0, hour_to=23):
    cond = (' AND weather_condition = ANY(CAST(:conds AS text[]))' if conditions else '')
    return (f"""SELECT obs_datetime, temperature_c, precip_mm, weather_condition, {wtrips(f)} AS trips
                FROM mart.weather_hourly
                WHERE full_date BETWEEN :start AND :end AND day_type = ANY(:days)
                  AND hour BETWEEN :h0 AND :h1{cond}""",
            f.p(h0=hour_from, h1=hour_to, conds=list(conditions)))


def holidays(f):
    return (f"""SELECT full_date, holiday_name, sum(trips) AS trips
                FROM mart.trip_daily WHERE {TRIP_WHERE_NODAY} AND is_holiday
                GROUP BY full_date, holiday_name ORDER BY trips""", f.p())


# ------------------------------------------------------------------ Rute & Pendapatan
def revenue_month(f):
    return (f"""SELECT year_month, user_type, sum(trips) AS trips, sum(revenue) AS revenue
                FROM mart.trip_daily WHERE {TRIP_WHERE}
                GROUP BY year_month, user_type ORDER BY year_month, user_type""", f.p())


def revenue_quarter(f):
    return (f"""SELECT quarter, user_type, sum(trips) AS trips, sum(revenue) AS revenue
                FROM mart.trip_daily WHERE {TRIP_WHERE}
                GROUP BY quarter, user_type ORDER BY quarter, user_type""", f.p())


ROUTE_WHERE = "year_month BETWEEN to_char(CAST(:start AS date), 'YYYY-MM') AND to_char(CAST(:end AS date), 'YYYY-MM')"


def top_routes(f, n=20):
    return (f"""SELECT start_station_name, end_station_name,
                       sum({rtrips(f)}) AS trips, sum(member_trips) AS member_trips, sum(casual_trips) AS casual_trips,
                       sum(total_revenue) AS revenue,
                       round(sum(avg_duration_min * trips) / NULLIF(sum(trips), 0), 1) AS avg_duration_min
                FROM mart.route_monthly WHERE {ROUTE_WHERE}
                GROUP BY start_station_id, start_station_name, end_station_id, end_station_name
                HAVING sum({rtrips(f)}) > 0
                ORDER BY trips DESC, revenue DESC LIMIT :n""", f.p(n=n))


def route_count(f):
    return (f"""SELECT count(*) AS routes FROM (
                    SELECT 1 FROM mart.route_monthly WHERE {ROUTE_WHERE}
                    GROUP BY start_station_id, end_station_id HAVING sum({rtrips(f)}) > 0) r""", f.p())


# ------------------------------------------------------------------ Kualitas Data
def dq_latest():
    return ('SELECT batch_id, check_name, severity, expected, actual, passed, checked_at '
            'FROM mart.dq_latest ORDER BY passed, severity, check_name', {})


def run_history(n=15):
    return ('SELECT batch_id, status, run_mode, months, rows_extracted, rows_rejected, rows_loaded, '
            'started_at, finished_at, duration_sec FROM mart.etl_run_history '
            'ORDER BY started_at DESC LIMIT :n', {'n': n})


def steps_latest():
    return ('SELECT batch_id, step, status, rows_in, rows_out, rows_rejected, duration_sec, message '
            'FROM mart.etl_step_latest ORDER BY logged_at', {})


def table_rows():
    return ("""SELECT 'mart.trip_daily (perjalanan)' AS objek, sum(trips) AS baris FROM mart.trip_daily
               UNION ALL SELECT 'mart.station_hourly (keberangkatan)', sum(departures) FROM mart.station_hourly
               UNION ALL SELECT 'mart.route_monthly (perjalanan rute)', sum(trips) FROM mart.route_monthly""", {})
