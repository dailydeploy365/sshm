"""Server storage with JSON persistence and macOS Keychain for passwords."""

import json
import subprocess
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

DATA_DIR = Path.home() / ".sshm"
SERVERS_FILE = DATA_DIR / "servers.json"
KEYCHAIN_SERVICE = "sshm"


@dataclass
class Server:
    name: str
    host: str
    user: str = "root"
    port: int = 22
    group: str = ""
    identity_file: str = ""
    sudo: bool = False
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Server":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in known})


class Storage:
    def __init__(self):
        DATA_DIR.mkdir(exist_ok=True)
        self.servers: list[Server] = []
        self.load()

    def load(self):
        if SERVERS_FILE.exists():
            data = json.loads(SERVERS_FILE.read_text())
            self.servers = [Server.from_dict(s) for s in data]
        else:
            self.servers = []

    def save(self):
        data = [s.to_dict() for s in self.servers]
        SERVERS_FILE.write_text(json.dumps(data, indent=2))

    def add_server(self, server: Server):
        self.servers.append(server)
        self.save()

    def update_server(self, server: Server):
        for i, s in enumerate(self.servers):
            if s.id == server.id:
                self.servers[i] = server
                break
        self.save()

    def delete_server(self, server_id: str):
        self.servers = [s for s in self.servers if s.id != server_id]
        self.save()
        self.delete_password(server_id)

    def get_server(self, server_id: str) -> Server | None:
        for s in self.servers:
            if s.id == server_id:
                return s
        return None

    # --- macOS Keychain via `security` CLI ---

    def get_password(self, server_id: str) -> str:
        try:
            result = subprocess.run(
                [
                    "security", "find-generic-password",
                    "-a", KEYCHAIN_SERVICE,
                    "-s", server_id,
                    "-w",
                ],
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                return result.stdout.strip()
        except Exception:
            pass
        return ""

    def set_password(self, server_id: str, password: str):
        self.delete_password(server_id)
        if password:
            subprocess.run(
                [
                    "security", "add-generic-password",
                    "-a", KEYCHAIN_SERVICE,
                    "-s", server_id,
                    "-w", password,
                ],
                capture_output=True,
            )

    def delete_password(self, server_id: str):
        subprocess.run(
            [
                "security", "delete-generic-password",
                "-a", KEYCHAIN_SERVICE,
                "-s", server_id,
            ],
            capture_output=True,
        )
