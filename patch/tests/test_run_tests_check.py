#!/usr/bin/env python3
"""
test_run_tests_check.py — preuve que `run_tests.py --check` mord sur un workflow.

Pourquoi ce test existe
-----------------------
`--check` porte la règle qui interdit à un workflow de nommer un test en direct :
c'est elle qui garde la liste unique (`tests.txt`) comme seule source. Une règle
de garde que rien ne met en échec n'est qu'une intention. Ce test la met en
échec **exprès**, dans un répertoire de workflows jetable hors du dépôt :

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
  5. le dépôt réel passe `--check` et le scan couvre tous ses workflows.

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


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="twouich-check-") as tmp:
        directory = pathlib.Path(tmp)
        good, bad = directory / "bon.yml", directory / "mauvais.yml"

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

    check("le répertoire de fixtures a été supprimé", not directory.exists(), str(directory))

    # 4. Dépôt réel : la liste est complète et tous les workflows sont scannés.
    real = [p for p in run_tests.WORKFLOWS.rglob("*")
            if p.is_file() and p.suffix.lower() in (".yml", ".yaml")]
    proc = subprocess.run([sys.executable, str(run_tests.__file__), "--check"],
                          cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    message = (proc.stdout + proc.stderr).strip()
    check("le dépôt réel passe --check", proc.returncode == 0, message)
    check(f"le scan réel couvre les {len(real)} workflow(s) du dépôt",
          f"{len(real)} workflow(s) sans test direct" in message, message)

    # 5. Ce test est branché sur la liste : son chemin y figure, portée `ci`.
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
