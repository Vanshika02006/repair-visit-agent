"""Starts local PostgreSQL and MongoDB when no external ones are configured, so the
project runs without Docker or a system install. Data lives in .local/."""
import atexit
import shutil
import subprocess
import time

from pymongo import MongoClient
from pymongo.errors import PyMongoError

from .config import MONGO_URL, POSTGRES_URL, ROOT

LOCAL = ROOT / ".local"


def postgres_url() -> str:
    if POSTGRES_URL:
        return POSTGRES_URL
    import pgserver
    LOCAL.mkdir(exist_ok=True)
    return pgserver.get_server(LOCAL / "pgdata").get_uri()     # stops itself when the program exits


def mongo_url() -> str:
    if _mongo_up():
        return MONGO_URL
    binary = LOCAL / "mongo" / "bin" / "mongod"
    program = str(binary) if binary.exists() else shutil.which("mongod")
    if not program or "127.0.0.1" not in MONGO_URL:
        raise SystemExit("MongoDB is not reachable. Run scripts/get_mongo.sh or set MONGO_URL (see README).")
    (LOCAL / "mongodata").mkdir(parents=True, exist_ok=True)
    port = MONGO_URL.rsplit(":", 1)[1].split("/")[0]
    process = subprocess.Popen(
        [program, "--dbpath", str(LOCAL / "mongodata"), "--port", port, "--bind_ip", "127.0.0.1",
         "--logpath", str(LOCAL / "mongod.log")], stdout=subprocess.DEVNULL)
    atexit.register(process.terminate)
    for _ in range(60):
        if _mongo_up():
            return MONGO_URL
        time.sleep(0.5)
    raise SystemExit("mongod did not start; see .local/mongod.log")


def _mongo_up() -> bool:
    try:
        MongoClient(MONGO_URL, serverSelectionTimeoutMS=400).admin.command("ping")
        return True
    except PyMongoError:
        return False
