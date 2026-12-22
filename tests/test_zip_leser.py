"""Eigener ZIP-Leser der Release-Endkontrolle (zip-leser.mjs, v1.7).

unzip und Python zipfile nehmen den Namen aus dem Unicode-Zusatzfeld 0x7075, Android den Rohnamen. Der Leser muss jede ZIP ablehnen, die
beiden Seiten Verschiedenes zeigen könnte, und unauffällige unverändert lesen. Braucht node (ab 22.2), sonst übersprungen.
"""
import hashlib
import pathlib
import shutil
import struct
import subprocess
import tempfile
import unittest
import zipfile
import zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
LESER = ROOT / "zip-leser.mjs"
NODE = shutil.which("node")


def upath(roh: str, zeigt: str) -> bytes:
    d = b"\x01" + struct.pack("<I", zlib.crc32(roh.encode())) + zeigt.encode()
    return struct.pack("<HH", 0x7075, len(d)) + d


def baue(eintraege, luecke=b"", anhang=b"") -> bytes:
    """eintraege: (Name, Inhalt, Zusatzfeld im CD, lokales Zusatzfeld[, lokaler Name])"""
    teile, cd, off = b"", b"", 0
    for name, daten, cx, lx, *rest in eintraege:
        n, ln, crc = name.encode(), (rest[0] if rest else name).encode(), zlib.crc32(daten)
        kopf = struct.pack("<HHHHHIII", 20, 0, 0, 0, 0x21, crc, len(daten), len(daten))
        lok = b"PK\x03\x04" + kopf + struct.pack("<HH", len(ln), len(lx)) + ln + lx + daten + luecke
        cd += b"PK\x01\x02" + struct.pack("<H", 20) + kopf + struct.pack("<HHHHHII", len(n), len(cx), 0, 0, 0, 0, off) + n + cx
        teile, off = teile + lok, off + len(lok)
    return teile + cd + b"PK\x05\x06" + struct.pack("<HHHHIIH", 0, 0, len(eintraege), len(eintraege), len(cd), off, 0) + anhang


@unittest.skipUnless(NODE, "node fehlt")
class ZipLeser(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self._t.name)
        self.addCleanup(self._t.cleanup)

    def lies(self, inhalt, *args, modus="--zip-summen"):
        z = self.dir / "a.zip"
        z.write_bytes(inhalt)
        return subprocess.run([NODE, str(LESER), modus, str(z), *args], capture_output=True, timeout=30)

    def test_sauber(self):
        r = self.lies(baue([("b/x.txt", b"zwei", b"", b"\0\0\0"), ("classes.dex", b"eins", b"", b"")]))
        self.assertEqual(r.returncode, 0, r.stderr)
        soll = "".join(f"{hashlib.sha256(d).hexdigest()}  {n}\n" for n, d in [("b/x.txt", b"zwei"), ("classes.dex", b"eins")])
        self.assertEqual(r.stdout.decode(), soll)

    def test_angriff_unicode_name(self):
        """Mutant unter dem Rohnamen, Original im Träger: zipfile zeigt je nach Fassung das Original, der Leser lehnt ab."""
        for cd, lokal in ((True, True), (True, False), (False, True)):
            a, b = upath("classes.dex", "k/h.bin"), upath("k/t.bin", "classes.dex")
            z = baue([("classes.dex", b"MUTANT", a if cd else b"", a if lokal else b""),
                      ("k/t.bin", b"ORIGINAL", b if cd else b"", b if lokal else b"")])
            r = self.lies(z)
            self.assertEqual(r.returncode, 1, (cd, lokal))
            self.assertEqual(r.stdout, b"")
            self.assertIn("usatzfeld", r.stderr.decode())

    def test_mehrdeutiger_aufbau(self):
        faelle = {
            "doppelter Name": baue([("a", b"1", b"", b""), ("a", b"2", b"", b"")]),
            "lokaler Name anders": baue([("a", b"1", b"", b"", "b")]),
            "Lücke": baue([("a", b"1", b"", b""), ("b", b"2", b"", b"")], luecke=b"XX"),
            "Anhang": baue([("a", b"1", b"", b"")], anhang=b"X"),
            "Pfad": baue([("a/../b", b"1", b"", b"")]),
            "Ordner": baue([("a/", b"", b"", b"")]),
            "Nicht-ASCII": baue([("ä", b"1", b"", b"")]),
        }
        kaputt = bytearray(baue([("a", b"1234", b"", b"")]))
        kaputt[31] ^= 1  # ein Datenbyte: CRC passt nicht mehr
        faelle["CRC"] = bytes(kaputt)
        for name, z in faelle.items():
            with self.subTest(name):
                self.assertEqual(self.lies(z).returncode, 1)

    def test_entpacken_nur_in_leeren_ordner(self):
        z = baue([("classes.dex", b"d", b"", b""), ("assets/p/x.js", b"j", b"", b""), ("assets/classes.dex", b"n", b"", b"")])
        ziel = self.dir / "z"
        ziel.mkdir()
        r = self.lies(z, str(ziel), modus="--zip-dex")
        self.assertEqual((r.returncode, r.stdout), (0, b"classes.dex\n"), r.stderr)
        self.assertEqual([p.name for p in ziel.iterdir()], ["classes.dex"])
        self.assertEqual(self.lies(z, str(ziel), modus="--zip-assets").returncode, 1)  # nicht leer

    def test_beispiel_zip_wie_web_build(self):
        """So schreibt web/build.sh die Beispiel-ZIP: der Leser muss sie annehmen."""
        q, z = ROOT / "examples" / "manual_buys.csv", self.dir / "b.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
            f.write(q, q.name)
        r = self.lies(z.read_bytes())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.decode().split(), [hashlib.sha256(q.read_bytes()).hexdigest(), q.name])


if __name__ == "__main__":
    unittest.main()
