#!/usr/bin/env python3
"""
test_run_tests_check.py — preuve que `run_tests.py --check` mord sur un workflow et un script.

Pourquoi ce test existe
-----------------------
`--check` porte deux règles de garde : un workflow ne nomme jamais un test en
direct (c'est elle qui garde la liste unique `tests.txt` comme seule source), et
tout script `patch/**/*.sh` doit passer `bash -n` — sinon une faute de syntaxe
ne se voit qu'au premier branchement d'appareil. Une règle que rien ne met en
échec n'est qu'une intention. Ce test les met en échec **exprès**, dans un
répertoire jetable hors du dépôt :

  1. un workflow qui nomme `patch/tests/test_apk.py` dans un `run:` en bloc, et
     un autre qui nomme `test_script_paths.py` dans un `run:` en ligne, font
     sortir le CLI (`--check`) avec le code 1 — code de sortie réel de `main()`,
     pas seulement le retour de `check()` ;
  2. le KO donne le fichier, la ligne et le nom fautif, et un seul défaut ;
  3. un workflow qui passe par la liste (`run_tests.py --check`, `--scope ci`)
     sort 0, même si un `name:` de step et un `env:` nomment un test et si un
     `echo` affiche un chemin `patch/tests/…` : seules les valeurs `run:`
     exécutées sont lues ;
  4. le vert revient dès que le workflow fautif est retiré — l'échec venait de
     lui, pas du répertoire ;
  5. un script `.sh` dont la syntaxe est fausse fait sortir 1, le KO nomme le
     fichier, et le vert revient dès qu'il est retiré ;
  6. le dépôt réel passe `--check`, et le scan couvre tous ses workflows et tous
     ses scripts bash ;
  7. chaque refus de la liste est prouvé sur un monde valide complet, avec un
     seul défaut introduit : fichier orphelin, commande en double, portée
     inconnue, portée vide et script absent.

Le test est lui-même branché sur la liste : il vérifie que son propre chemin y
figure, dans une portée jouée par la CI. Retirer sa ligne de `tests.txt` fait
donc échouer `--check` (test orphelin) **et** ce test.

`run_tests.check()` lit une globale de module (`WORKFLOWS`) et nomme ses KO par
un chemin relatif au dépôt : le test remplace la globale, puis la restaure, et
supprime son répertoire. Il ne touche jamais `.github/workflows/` et ne dépend
pas du répertoire courant.

Usage :  python patch/tests/test_run_tests_check.py
Sortie : 0 si toutes les vérifications passent, 1 sinon.
"""
from __future__ import annotations

import contextlib
import io
import pathlib
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8")

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SELF = HERE / "test_run_tests_check.py"

sys.path.insert(0, str(HERE))
import run_tests  # noqa: E402  (le lanceur lui-même, importé depuis son dossier)

checks: list[tuple[str, bool, str]] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    checks.append((label, bool(ok), detail))


def workflow(*runs: str, block: bool = True) -> str:
    """Workflow minimal réaliste : un step qui exécute `runs`, un step de métadonnées."""
    lines = ["name: fixture", "on: push", "jobs:", "  check:", "    runs-on: ubuntu-latest",
             "    steps:", "      - name: étape", "        shell: bash"]
    if block:
        lines.append("        run: |")
        lines += [f"          {run}" for run in runs]
    else:
        lines.append(f"        run: {runs[0]}")
    # Métadonnées qui nomment un test et affichent un chemin de test : jamais
    # exécutées, donc permises. C'est le cas « pas de faux positif ».
    lines += ["      - name: test_apk.py", "        env:",
              "          CIBLE: test_script_paths.py", "        run: |",
              "          echo 'liste : patch/tests/tests.txt'"]
    return "\n".join(lines) + "\n"


def line_of(text: str, needle: str) -> int:
    return next(n for n, line in enumerate(text.splitlines(), 1) if needle in line)


def run_cli(directory: pathlib.Path) -> tuple[int, str]:
    """`run_tests.py --check` sur ce répertoire : code de sortie réel du CLI."""
    saved_workflows, saved_argv = run_tests.WORKFLOWS, sys.argv
    output = io.StringIO()
    run_tests.WORKFLOWS, sys.argv = directory, ["run_tests.py", "--check"]
    try:
        with contextlib.redirect_stdout(output):
            status = run_tests.main()
    finally:
        run_tests.WORKFLOWS, sys.argv = saved_workflows, saved_argv
    return status, output.getvalue()


GOOD = ("python patch/tests/run_tests.py --check",
        "python patch/tests/run_tests.py --scope ci")
BAD_BLOCK, BAD_INLINE = ("python patch/tests/test_apk.py",
                         "python patch/tests/test_script_paths.py")

# Monde de fixtures : sept scripts, un par portée. Chaque refus de `--check`
# part de ce monde valide et n'ajoute qu'un défaut, pour que le KO affiche
# « 1 défaut(s) » : le test prouve la règle visée, pas un amas d'erreurs.
FIXTURE_NAMES = tuple(f"test_{letter}.py" for letter in "abcdefg")


def base_entries() -> list[tuple[int, tuple[str, ...], str]]:
    scopes = ("ci", "behaviour", "local", "dist", "release", "device", "radar")
    return [(number, (scope,), f"python patch/tests/{name}")
            for number, (scope, name) in enumerate(zip(scopes, FIXTURE_NAMES), 1)]


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="twouich-check-") as tmp:
        directory = pathlib.Path(tmp)
        good, bad = directory / "bon.yml", directory / "mauvais.yml"

        # ── 0. Refus de la liste : un défaut à la fois ────────────────────
        fake = directory / "repo"
        tests_dir = fake / "patch" / "tests"
        tests_dir.mkdir(parents=True)
        for name in FIXTURE_NAMES:
            (tests_dir / name).write_text("", encoding="utf-8")
        (fake / "patch" / "fixture.sh").write_text("#!/bin/bash\necho ok\n",
                                                    encoding="utf-8")
        workflows_dir = directory / "workflows"
        workflows_dir.mkdir()

        current = {"entries": base_entries()}

        def fake_read_manifest(*_args, **_kwargs):
            return list(current["entries"])

        saved = (run_tests.ROOT, run_tests.WORKFLOWS, run_tests.SHELL_ROOT,
                 run_tests.read_manifest)
        run_tests.ROOT = fake
        run_tests.SHELL_ROOT = fake / "patch"
        run_tests.read_manifest = fake_read_manifest
        try:
            status, output = run_cli(workflows_dir)
            check("le monde de fixtures passe --check", status == 0, output.strip())
            check("le monde de fixtures couvre 7 entrées et 7 tests",
                  "7 entrées, 7 fichier(s) de test couverts" in output, output.strip())

            def scenario(label: str, entries, expected: str) -> None:
                current["entries"] = entries
                status, output = run_cli(workflows_dir)
                check(f"le CLI sort 1 sur {label}", status == 1, output.strip())
                check(f"le KO nomme {label} (un seul défaut)",
                      expected in output and "1 défaut(s)" in output, output.strip())

            # Fichier de test présent sur disque, absent de la liste.
            orphan = tests_dir / "test_orphelin.py"
            orphan.write_text("", encoding="utf-8")
            scenario("un fichier orphelin", base_entries(),
                     "test_orphelin.py absent de la liste")
            orphan.unlink()

            # Même commande deux fois.
            duplicate = base_entries() + [(7, ("ci",), "python patch/tests/test_a.py")]
            scenario("une commande en double", duplicate,
                     "commande en double : python patch/tests/test_a.py")

            # Portée déclarée par SCOPES mais absente de la liste.
            unknown = base_entries()
            unknown[0] = (1, ("ci", "behaviour", "bogus"), unknown[0][2])
            scenario("une portée inconnue", unknown, "portée inconnue ['bogus']")

            # `radar` n'est plus utilisée nulle part : sa ligne disparaît, et
            # le fichier de test avec elle pour ne pas créer d'orphelin.
            empty = [entry for entry in base_entries() if "radar" not in entry[1]]
            (tests_dir / "test_g.py").unlink()
            scenario("une portée vide", empty, "portée radar déclarée mais vide")
            (tests_dir / "test_g.py").write_text("", encoding="utf-8")

            # Une entrée pointe vers un script qui n'existe pas — les deux
            # extensions suivent le même contrôle, elles sont donc exercées.
            for command in ("python patch/tests/test_absent.py",
                            "bash patch/tests/absent.sh"):
                absent = base_entries()
                absent[-1] = (6, ("radar",), command)
                (tests_dir / "test_g.py").unlink()
                token = command.split()[-1]
                scenario(f"un script absent ({token.rsplit('.', 1)[1]})", absent,
                         f"{token} n'existe pas")
                (tests_dir / "test_g.py").write_text("", encoding="utf-8")
        finally:
            (run_tests.ROOT, run_tests.WORKFLOWS, run_tests.SHELL_ROOT,
             run_tests.read_manifest) = saved

        # 1. Appel par la liste unique : accepté, et le workflow est bien lu.
        good.write_text(workflow(*GOOD), encoding="utf-8")
        status, output = run_cli(directory)
        check("le CLI accepte un workflow qui passe par la liste", status == 0, output.strip())
        check("ce workflow a bien été scanné (1 workflow sans test direct)",
              "1 workflow(s) sans test direct" in output, output.strip())

        # 2. Test nommé en direct : les deux formes `run:` de YAML.
        for form, text, needle, stem in (
            ("en bloc", workflow(BAD_BLOCK), BAD_BLOCK, "test_apk"),
            ("en ligne", workflow(BAD_INLINE, block=False), BAD_INLINE, "test_script_paths"),
        ):
            bad.write_text(text, encoding="utf-8")
            status, output = run_cli(directory)
            where = f"mauvais.yml:{line_of(text, needle)} nomme un test en direct ({stem})"
            check(f"le CLI sort 1 sur un test nommé en direct (run: {form})", status == 1,
                  output.strip())
            check(f"le KO nomme le fichier, la ligne et le test (run: {form})",
                  where in output and "1 défaut(s)" in output, output.strip())

        # 3. Retrait du fautif : le vert revient — l'échec venait bien de lui.
        bad.unlink()
        status, output = run_cli(directory)
        check("sans le workflow fautif, le même répertoire repasse", status == 0, output.strip())

        # 4. Une faute de syntaxe dans un script : le terrain ne doit plus être
        #    le premier à la voir. Même répertoire jetable, autre globale.
        saved_shell = run_tests.SHELL_ROOT
        run_tests.SHELL_ROOT = directory
        try:
            (directory / "bon.sh").write_text("#!/bin/bash\necho ok\n", encoding="utf-8")
            broken = directory / "mauvais.sh"
            broken.write_text("#!/bin/bash\nif [ 1 = 1 ]; then\n  echo ok\n", encoding="utf-8")
            status, output = run_cli(directory)
            check("le CLI sort 1 sur une faute de syntaxe (`bash -n`)", status == 1, output.strip())
            check("le KO nomme le script fautif et la ligne",
                  "mauvais.sh : bash -n échoue" in output and "line " in output, output.strip())
            broken.unlink()
            status, output = run_cli(directory)
            check("sans le script fautif, le même répertoire repasse", status == 0, output.strip())

            # Un garde qui ne trouve rien à vérifier ne garde rien : il doit
            # échouer, pas afficher « 0 script valide ».
            empty = directory / "vide"
            empty.mkdir()
            run_tests.SHELL_ROOT = empty
            status, output = run_cli(directory)
            check("un garde sans script à vérifier échoue au lieu de passer", status == 1,
                  output.strip())
            check("le KO dit qu'aucun script n'a été trouvé", "aucun script bash" in output,
                  output.strip())
            run_tests.SHELL_ROOT = directory
        finally:
            run_tests.SHELL_ROOT = saved_shell

    check("le répertoire de fixtures a été supprimé", not directory.exists(), str(directory))

    # 5. Dépôt réel : la liste est complète, tous les workflows et scripts sont scannés.
    real = [p for p in run_tests.WORKFLOWS.rglob("*")
            if p.is_file() and p.suffix.lower() in (".yml", ".yaml")]
    proc = subprocess.run([sys.executable, str(run_tests.__file__), "--check"],
                          cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    message = (proc.stdout + proc.stderr).strip()
    check("le dépôt réel passe --check", proc.returncode == 0, message)
    check(f"le scan réel couvre les {len(real)} workflow(s) du dépôt",
          f"{len(real)} workflow(s) sans test direct" in message, message)
    # Compte indépendant de `shell_scripts()` : si la racine du garde est
    # fausse, ce test doit le voir, pas répéter sa réponse.
    scripts = sorted(p for p in (ROOT / "patch").glob("**/*.sh") if p.is_file())
    check(f"le dépôt expose {len(scripts)} script(s) bash à vérifier", len(scripts) >= 1,
          f"{len(scripts)} trouvé(s)")
    check(f"`--check` vérifie les {len(scripts)} scripts bash du dépôt",
          f"{len(scripts)} script(s) bash valides" in message, message)

    # 6. Ce test est branché sur la liste : son chemin y figure, portée `ci`.
    entries = run_tests.read_manifest()
    wanted = SELF.relative_to(ROOT).as_posix()
    mine = [(scopes, command) for _, scopes, command in entries if wanted in command]
    check(f"la liste nomme ce test ({wanted})", len(mine) == 1, f"trouvé {len(mine)} fois")
    check("ce test est dans une portée jouée par la CI",
          bool(mine) and "ci" in mine[0][0], str(mine[0][0]) if mine else "absent")

    width = max(len(label) for label, _, _ in checks)
    failed = 0
    for label, ok, detail in checks:
        print(f"[{'OK ' if ok else 'KO '}] {label.ljust(width)}")
        if not ok:
            failed += 1
            if detail:
                print(f"        -> {detail.splitlines()[-1]}")
    print(f"\n{len(checks) - failed}/{len(checks)} verifications passees")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
