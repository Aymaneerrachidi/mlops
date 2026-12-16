"""Test a logical backup in a uniquely named database. No dump on the host."""
import subprocess
import uuid

def database(*args, capture=False):
    result = subprocess.run(["docker", "compose", "-f", "compose.deploy.yaml", "exec", "-T", "db",
                             *args], check=True, stdout=subprocess.PIPE if capture else subprocess.DEVNULL)
    if capture:
        return result.stdout.decode().strip()

user = database("printenv", "POSTGRES_USER", capture=True)
source = database("printenv", "POSTGRES_DB", capture=True)
temp = "check_" + uuid.uuid4().hex
archive = "/tmp/" + temp + ".dump"
def sql(name, query):
    return database("psql", "-X", "-v", "ON_ERROR_STOP=1", "-U", user, "-d", name, "-tAc", query,
                    capture=True)

def inventory(name):
    # Only counts and schema revision leave the container.
    tables = ("users", "vehicles", "rides", "ride_quotes", "carpool_trips", "carpool_bookings",
              "booking_messages", "fuel_readings", "pricing_parameters")
    query = "SELECT version_num," + ",".join(f"(SELECT count(*) FROM {t})" for t in tables)
    return sql(name, query + " FROM alembic_version")

before = inventory(source)
database("createdb", "-U", user, temp)
try:
    database("pg_dump", "-U", user, "-d", source, "-Fc", "-f", archive)
    database("pg_restore", "--exit-on-error", "--no-owner", "--no-privileges",
             "-U", user, "-d", temp, archive)
    if not before or inventory(temp) != before or inventory(source) != before:
        raise RuntimeError("Snapshot mismatch or concurrent activity. Repeat on a quiet database.")
    if sql(temp, "SELECT ST_SRID(ST_SetSRID(ST_Point(0,0),4326))") != "4326":
        raise RuntimeError("PostGIS unavailable after restore")
    print("Restore OK: schema revision, nine table counts and PostGIS")
finally:
    try:
        database("rm", "-f", archive)
    finally:
        database("dropdb", "-U", user, temp)
