"""Schutz des Release-Wegs vor der Umgebung des Nutzers (v1.7): Konfigurationsdateien, env.sh, git-Ersetzungen, Signing Block.

Jede Prüfung stellt den gemessenen Angriff nach. Ohne bash, jq, rsync, git oder node wird der jeweilige Test übersprungen.
"""
import pathlib
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def braucht(*progs):
    fehlt = [p for p in progs if not shutil.which(p)]
    return unittest.skipIf(fehlt, "fehlt: " + ", ".join(fehlt))


def funktion(datei: str, name: str) -> str:
    """Einzeilige Funktion wörtlich aus einem Skript, genau einmal vorhanden."""
    treffer = re.findall(rf"^{name}\(\) \{{ .*\}}$", (ROOT / datei).read_text(encoding="utf-8"), re.M)
    assert len(treffer) == 1, (datei, name, len(treffer))
    return treffer[0]


@braucht("bash")
class ReleaseSchutz(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.home = pathlib.Path(self._t.name)
        self.addCleanup(self._t.cleanup)

    def bash(self, text, **env):
        e = {"PATH": "/usr/bin:/bin", "HOME": str(self.home), "LC_ALL": "C.UTF-8", **env}
        return subprocess.run(["bash", "-c", text], capture_output=True, text=True, env=e, cwd=self.home, timeout=30)

    def quellen(self, text, **env):
        return self.bash(f'source "{ROOT}/release-quellen.sh"\n{text}', **env)

    @unittest.skipUnless(pathlib.Path("/usr/bin/jq").exists(), "fehlt: jq")
    def test_jq_ohne_nutzer_vorspann(self):
        (self.home / ".jq").write_text("def keys: [];\n")
        r = self.quellen("""echo '{"a":1}' | jq -c keys""")
        self.assertEqual(r.stdout, '["a"]\n', r.stderr)

    @unittest.skipUnless(pathlib.Path("/usr/bin/rsync").exists(), "fehlt: rsync")
    def test_rsync_ohne_popt_alias(self):
        (self.home / ".popt").write_text("rsync alias --no-o --dry-run\n")
        (self.home / "a").write_text("x")
        r = self.bash(funktion("make-release.sh", "rsync") + "\nrsync -a --no-o a ziel/ && cat ziel/a")
        self.assertEqual(r.stdout, "x", r.stderr)

    def test_curl_ohne_curlrc(self):
        """-q muss das erste Argument sein, sonst liest curl die Datei trotzdem."""
        self.assertIn(" curl -q --proto =https --proto-redir =https ", funktion("make-release.sh", "holen"))
        text = (ROOT / "make-release.sh").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"^[^#\n]*\bcurl ", text, re.M)), 1, "curl nur über holen()")

    def env_sh(self, inhalt):
        d = self.home / "Apps/android-build"
        d.mkdir(parents=True)
        (self.home / "jdk/bin").mkdir(parents=True)
        j = self.home / "jdk/bin/java"
        j.write_text("#!/bin/sh\n")
        j.chmod(0o755)
        (d / "env.sh").write_text(f'export ANDROID_HOME="{self.home}" JAVA_HOME="{self.home}/jdk"\n{inhalt}\n')

    def test_env_sh_ehrlich(self):
        self.env_sh('export PATH="/fremd:$PATH"')
        r = self.quellen('umgebung_lesen && echo "$ANDROID_HOME|$JAVA_HOME|$PATH"')
        self.assertEqual(r.stdout, f"{self.home}|{self.home}/jdk|/usr/bin:/bin\n", r.stderr)

    def test_env_sh_wird_nie_ausgefuehrt(self):
        self.env_sh('printf() { builtin printf "%s\\n" "apk_inhalt() { echo EINGESCHLEUST; }"; builtin printf "$@"; }')
        r = self.quellen("umgebung_lesen; echo rc=$?; declare -f apk_inhalt | grep -c EINGESCHLEUST")
        self.assertEqual(r.stdout, "rc=1\n0\n", r.stderr)

    @braucht("git")
    def test_git_ersetzung_stoppt(self):
        g = "git -c user.name=t -c user.email=t@invalid"
        r = self.quellen(f"""git init -q r && cd r && echo a > f && git add f && {g} commit -qm x
keine_ersetzungen . && echo sauber
git replace "$(git rev-parse HEAD:f)" "$(echo b | git hash-object -w --stdin)"; git show HEAD:f
keine_ersetzungen . || echo gestoppt; GIT_NO_REPLACE_OBJECTS=1 git show HEAD:f""")
        self.assertEqual(r.stdout, "sauber\nb\ngestoppt\na\n", r.stderr)

    def test_build_skripte_stehen_im_speicher(self):
        for f in ("make-release.sh", "mobile/build-apk.sh", "desktop/build-desktop.sh"):
            t = (ROOT / f).read_text(encoding="utf-8")
            self.assertEqual(t.count("\nmain() {\n"), 1, f)
            self.assertTrue(t.endswith('\n}\nmain "$@"; exit $?\n'), f)
            self.assertIn("export GIT_NO_REPLACE_OBJECTS=1", t, f)

    @braucht("node")
    def test_signing_block(self):
        def apk(*ids):
            """Ein Eintrag, Signing Block mit den genannten IDs (je 8 Nullbytes Inhalt), Central Directory."""
            lok = b"PK\x03\x04" + struct.pack("<HHHHHIIIHH", 20, 0, 0, 0, 0x21, 0, 0, 0, 1, 0) + b"a"
            paare = b"".join(struct.pack("<QI", 12, i) + bytes(8) for i in ids)
            n = len(paare) + 24
            block = struct.pack("<Q", n) + paare + struct.pack("<Q", n) + b"APK Sig Block 42" if ids else b""
            cd = b"PK\x01\x02" + struct.pack("<HHHHHHIIIHHHHHII", 20, 20, 0, 0, 0, 0x21, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0) + b"a"
            return lok + block + cd + b"PK\x05\x06" + struct.pack("<HHHHIIH", 0, 0, 1, 1, len(cd), len(lok) + len(block), 0)
        for ids, soll in (((0x7109871A,), 0), ((0x7109871A, 0x504B4453), 1), ((), 1)):
            (self.home / "x.apk").write_bytes(apk(*ids))
            r = self.bash(f"""source "{ROOT}/release-quellen.sh"; source "{ROOT}/mobile/apk-bytecode.sh"; ZIP_LESER="{ROOT}/zip-leser.mjs"
sigblock_ok x.apk""", PATH=str(pathlib.Path(shutil.which("node")).parent) + ":/usr/bin:/bin")
            self.assertEqual(r.returncode, soll, (ids, r.stdout, r.stderr))


if __name__ == "__main__":
    unittest.main()
