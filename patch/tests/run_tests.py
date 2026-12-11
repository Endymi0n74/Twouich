#!/usr/bin/env python3
r"""
run_tests.py — joue la liste unique des tests (patch/tests/tests.txt).

La liste vit dans un seul fichier, lu par quatre endroits : ce script pour la CI
et le job radar, `test_script_paths.py` pour le rejeu depuis un répertoire
étranger, et `AGENTS.md` §5 qui renvoie vers elle. Avant, chaque endroit avait sa
copie, et un test pouvait rester orphelin — `test_vaft.py` n'était joué nulle
part pendant des semaines.

`--check` refuse une liste incomplète, un script `patch/**/*.sh` dont la syntaxe
bash est invalide (`bash -n`), et, pour les commandes littérales, tout workflow
qui nommerait un test en direct dans un `run:` : tout fichier de test
du dépôt doit y figurer, tout script nommé par une entrée doit exister, aucune
commande ne doit apparaître deux fois, et un test ne doit être nommé que par ce
script (ce serait une deuxième liste). Seules les valeurs `run:` sont lues :
`name:`, `env:` ou `paths:` ne peuvent rien lancer.
Les continuations `\` sont rejointes (un antislash final impair, hors single
quotes) et chaque ligne est découpée sur `;`, `&&`, `&`, `|` et les parenthèses,
guillemets et commentaire respectés. Seules les commandes qui commencent par une
affectation, un mot réservé, un interpréteur, un lanceur ou un chemin exécutable
sont examinées, donc `echo "test_apk"` et `ls patch/tests` passent. Limites
assumées : le scan textuel ne suit pas une valeur construite ou lue ailleurs
(variable d'une ligne précédente, nom reconstruit par variables, backticks,
fichier, pipe) ; le contenu d'un heredoc n'est pas examiné. `--scope` joue les
entrées d'une portée.

Usage :
    python patch/tests/run_tests.py --check
    python patch/tests/run_tests.py --scope ci
    python patch/tests/run_tests.py --scope dist
    python patch/tests/run_tests.py --scope local --scope device
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import pathlib
import re
import shlex
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MANIFEST = HERE / "tests.txt"
WORKFLOWS = ROOT / ".github" / "workflows"
SHELL_ROOT = ROOT / "patch"
SCOPES = ("ci", "behaviour", "local", "dist", "release", "device", "radar")

# Tout fichier pose dans patch/tests est un test, sauf le lanceur lui-meme et
# les fixtures : la regle ne depend donc ni d'un prefixe ni d'un sous-dossier
# (un test nomme autrement ne peut plus exister sans etre joue).
TEST_GLOBS = ("patch/tests/**/*.py", "patch/tests/**/*.sh", "patch/test*.sh")
NOT_TESTS = {"run_tests.py"}
FIXTURES = "fixtures"

# Un argument qui désigne un fichier du dépôt (relatif à la racine).
REPO_PATH = re.compile(r"^(?:patch|dist|keys|tools)/")

# Sous Windows, le « bash » du PATH peut être le lanceur WSL, dont l'espace de
# noms n'est pas celui de Git Bash : un script du dépôt y échoue. Même
# découverte explicite que test_script_paths.py.
GIT_BASH = (r"C:\Program Files\Git\bin\bash.exe",
            r"C:\Program Files\Git\usr\bin\bash.exe",
            r"C:\Program Files (x86)\Git\bin\bash.exe")

# Un workflow ne lance un test que par run_tests.py. On refuse tout nom de
# test (avec ou sans extension, chemin, guillemets ou `-m`), tout chemin
# `patch/test…` autre que run_tests.py (dossier et glob compris), et tout
# lanceur générique qui découvrirait les tests sans les nommer. Un commentaire
# de ligne entière n'exécute rien : il reste permis.
RUNNER = re.compile(
    r"(?:(?<=-m)|(?<![\w-]))(?:pytest|py\.test|unittest|tox|nox)(?![\w-])")
TEST_PATH = re.compile(r"patch/test(?!s/run_tests\.py(?![\w.-]))")

# Une commande peut lancer un programme si elle commence par des affectations
# (même quotées) et des mots réservés shell, puis un interpréteur, un lanceur
# ou un chemin exécutable. `\.` est le `source` de POSIX.
ASSIGN = r"""[A-Za-z_]\w*=(?:"[^"]*"|'[^']*'|(?:\\\s|\S)*)"""
RESERVED = r"(?:if|then|elif|else|while|until|do|done|!|\{|\})"
EXEC = re.compile(
    rf"^(?:\s*{ASSIGN})*(?:\s*{RESERVED})*\s*(?:"
    r"python[0-9.]*|py|bash|sh|source|\.|eval|env|sudo|exec|command|nohup|"
    r"time|timeout|nice|stdbuf|xargs|pipenv|poetry|uv|su|runuser|pytest|py\.test|"
    r"unittest|tox|nox)(?![\w])")
DIRECT = re.compile(
    rf"^(?:\s*{ASSIGN})*(?:\s*{RESERVED})*\s*(?:\.{{0,2}}/|[\w.-]+/)")
HEREDOC = re.compile(r"""<<-?\s*(?:'([^']+)'|"([^"]+)"|\\?([^\s;|&()<>]+))""")
ASSIGN_TOKEN = re.compile(ASSIGN)


def read_manifest(manifest: pathlib.Path = MANIFEST) -> list[tuple[int, tuple[str, ...], str]]:
    """[(ligne, portées, commande)] — les commentaires et blancs sont ignorés."""
    entries = []
    for number, line in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            raise SystemExit(f"{manifest.name}:{number} : portées puis commande attendues")
        entries.append((number, tuple(parts[0].split(",")), parts[1]))
    return entries


def join_continuations(block: list[tuple[int, str]]) -> list[tuple[int, str]]:
    r"""Une commande par entrée : un `\` final impair, hors `'`, colle la suivante."""
    joined: list[tuple[int, str]] = []
    start, buffer, single, double = 0, "", False, False
    for number, text in block:
        if not buffer:
            start = number
        buffer += text
        escaped = False
        for char in text:
            if single:
                single = char != "'"
            elif double:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    double = False
            elif escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == "'":
                single = True
            elif char == '"':
                double = True
        trailing = len(text) - len(text.rstrip("\\"))
        if trailing % 2 and not single:
            buffer = buffer[:-1]
            continue
        joined.append((start, buffer))
        buffer = ""
    if buffer:
        joined.append((start, buffer))
    return joined


def heredoc_delimiters(line: str) -> list[str]:
    """Délimiteurs des heredocs ouverts hors guillemets, dans l'ordre."""
    delimiters: list[str] = []
    single = double = escaped = False
    index = 0
    while index < len(line):
        char = line[index]
        if escaped:
            escaped = False
        elif char == "\\" and not single:
            escaped = True
        elif single:
            single = char != "'"
        elif double:
            double = char != '"'
        elif char == "'":
            single = True
        elif char == '"':
            double = True
        elif char == "#" and (index == 0 or line[index - 1].isspace()):
            break
        elif line.startswith("<<", index):
            match = HEREDOC.match(line, index)
            if match:
                delimiters.append(match.group(1) or match.group(2) or match.group(3))
                index = match.end()
                continue
        index += 1
    return delimiters


def strip_heredocs(block: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Retire les corps de heredoc : leur contenu est une donnée, pas une commande."""
    kept: list[tuple[int, str]] = []
    index = 0
    while index < len(block):
        number, text = block[index]
        kept.append((number, text))
        delimiters = heredoc_delimiters(text)
        index += 1
        for delimiter in delimiters:
            while index < len(block) and block[index][1].strip() != delimiter:
                index += 1
            index += 1
    return kept


def run_commands(text: str) -> list[tuple[int, str]]:
    """[(ligne, commande)] — valeurs `run:` du YAML, continuations rejointes."""
    lines = text.splitlines()
    commands: list[tuple[int, str]] = []
    index = 0
    while index < len(lines):
        key = re.match(r"^(\s*)(?:-\s+)?run:\s*(.*)$", lines[index])
        if not key:
            index += 1
            continue
        indent, first = len(key.group(1)), key.group(2).strip()
        if first[:1] not in "|>":
            quoted = re.match(r"""^(['"])(.*?)\1(?:\s+#.*)?$""", first)
            commands.append((index + 1, quoted.group(2) if quoted else first))
            index += 1
            continue
        index += 1
        block: list[tuple[int, str]] = []
        while index < len(lines):
            raw = lines[index]
            if raw.strip() and len(raw) - len(raw.lstrip()) <= indent:
                break
            block.append((index + 1, raw))
            index += 1
        base = min((len(raw) - len(raw.lstrip()) for _, raw in block if raw.strip()),
                   default=indent + 1)
        content = [(number, raw[base:] if raw.strip() else "") for number, raw in block]
        if first.startswith(">"):
            folded = " ".join(text.strip() for _, text in content if text.strip())
            if folded:
                commands.append((next(number for number, text in content if text.strip()), folded))
        else:
            commands += join_continuations(strip_heredocs(content))
    return commands


def split_commands(line: str) -> list[str]:
    """Segments d'une ligne shell : guillemets et commentaire respectés."""
    segments: list[str] = []
    current: list[str] = []
    single = double = escaped = False
    for char in line:
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\" and not single:
            current.append(char)
            escaped = True
        elif single:
            current.append(char)
            single = char != "'"
        elif double:
            current.append(char)
            double = char != '"'
        elif char == "'":
            single = True
            current.append(char)
        elif char == '"':
            double = True
            current.append(char)
        elif char == "#" and (not current or current[-1].isspace()):
            break
        elif char in ";&|()":
            if current:
                segments.append("".join(current).strip())
                current = []
        else:
            current.append(char)
    if current:
        segments.append("".join(current).strip())
    return [segment for segment in segments if segment]


def split_command(command: str, *, absolute: bool = False) -> list[str]:
    """argv d'une entrée. `absolute` pour l'exécuter hors de la racine."""
    argv = shlex.split(command)
    if argv and argv[0] in ("python", "python3"):
        argv[0] = sys.executable
    if argv and argv[0] == "bash" and os.name == "nt":
        argv[0] = next((c for c in GIT_BASH if pathlib.Path(c).is_file()), argv[0])
    if absolute:
        argv = [str(ROOT / a) if REPO_PATH.match(a) else a for a in argv]
    return argv


def test_files() -> list[pathlib.Path]:
    found: list[pathlib.Path] = []
    for pattern in TEST_GLOBS:
        found += [p for p in ROOT.glob(pattern) if p.is_file()]
    return sorted(
        p for p in set(found)
        if p.name not in NOT_TESTS and FIXTURES not in p.relative_to(ROOT).parts
    )


def shell_scripts() -> list[pathlib.Path]:
    """Tous les scripts bash du dossier patch, recursivement."""
    return sorted(p for p in SHELL_ROOT.glob("**/*.sh") if p.is_file())


def shell_syntax_errors(scripts: list[pathlib.Path]) -> list[str]:
    """`bash -n` sur chaque script : une faute de syntaxe ne se voit qu'au terrain."""
    bash = split_command("bash")[0]
    errors: list[str] = []
    for path in scripts:
        rel = (path.relative_to(ROOT) if path.is_relative_to(ROOT) else path).as_posix()
        try:
            result = subprocess.run([bash, "-n", str(path)], capture_output=True,
                                    text=True, encoding="utf-8", errors="replace")
        except OSError as exc:
            return [f"bash introuvable ({bash}) : {exc.strerror} — syntaxe non vérifiée"]
        if result.returncode != 0:
            detail = " ".join((result.stderr or result.stdout).split())
            detail = detail.replace(rel + ": ", "", 1)
            errors.append(f"{rel} : bash -n échoue — {detail}")
    return errors


def flat(line: str) -> str:
    """Chemin comparable : antislashs, `//` et `/./` ramenés à `/`."""
    return re.sub(r"/\./|//+", "/", line.replace("\\", "/"))


def manifest_scripts(entries: list[tuple[int, tuple[str, ...], str]]) -> set[str]:
    """Chemins relatifs des scripts de la liste, hors lanceur."""
    scripts = {token.replace("\\", "/")
               for _, _, command in entries
               for token in shlex.split(command)
               if token.endswith((".py", ".sh"))}
    scripts.discard("patch/tests/run_tests.py")
    return scripts


def test_names(scripts: set[str]) -> re.Pattern[str]:
    """Motif des noms de test, sans extension (`test_apk`, `check-secrets`)."""
    names = {pathlib.PurePosixPath(script).stem for script in scripts}
    if not names:
        return re.compile(r"(?!)")
    return re.compile(r"(?:(?<=-m)|(?<![\w-]))(?:" + "|".join(map(re.escape, sorted(names)))
                      + r")(?![\w-])")


def glob_test(line: str, scripts: set[str]) -> str | None:
    """Jeton à métacaractère qui désignerait un script de la liste (`patch/check-*.py`)."""
    for token in re.findall(r"[^\s'\"`;|&()<>]+", line):
        token = token.rstrip(":,.")
        if set(token).isdisjoint("*?[") or ("/" not in token and not token.endswith((".py", ".sh"))):
            continue
        if any(fnmatch.fnmatchcase(script, token) or
               fnmatch.fnmatchcase(pathlib.PurePosixPath(script).name, token)
               for script in scripts):
            return token
    return None


def direct_test(text: str, names: re.Pattern[str], scripts: set[str]) -> str | None:
    """Premier test nommé dans un texte de commande, sinon None."""
    match = names.search(text) or RUNNER.search(text) or TEST_PATH.search(flat(text))
    if match:
        return match.group(0)
    return glob_test(text, scripts)


def check() -> int:
    errors: list[str] = []
    entries = read_manifest()
    files = test_files()
    commands = [command for _, _, command in entries]
    used: set[str] = set()

    for number, scopes, command in entries:
        used.update(scopes)
        unknown = [s for s in scopes if s not in SCOPES]
        if unknown:
            errors.append(f"ligne {number} : portée inconnue {unknown} — connues : {list(SCOPES)}")
        for token in command.split():
            if token.endswith((".py", ".sh")) and not (ROOT / token).is_file():
                errors.append(f"ligne {number} : {token} n'existe pas")
    for scope in SCOPES:
        if scope not in used:
            errors.append(f"portée {scope} déclarée mais vide — la retirer de SCOPES ou l'utiliser")
    for command in sorted({c for c in commands if commands.count(c) > 1}):
        errors.append(f"commande en double : {command}")
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        if not any(rel in command for command in commands):
            errors.append(f"{rel} absent de la liste — ce test ne serait jamais joué")

    scripts = manifest_scripts(entries)
    names = test_names(scripts)
    workflows = sorted(p for p in WORKFLOWS.rglob("*")
                       if p.is_file() and p.suffix.lower() in (".yml", ".yaml"))
    for workflow in workflows:
        # Hors racine (fixture de test) : le chemin absolu reste lisible.
        rel = (workflow.relative_to(ROOT) if workflow.is_relative_to(ROOT) else workflow).as_posix()
        for number, code in run_commands(workflow.read_text(encoding="utf-8")):
            code = code.strip()
            if not code or code.startswith("#"):
                continue
            segments = split_commands(code)
            assignments = [token for segment in segments
                           for token in ASSIGN_TOKEN.findall(segment)]
            for segment in segments:
                text = segment
                words = segment.split()
                if words and pathlib.PurePosixPath(words[0]).name == "find":
                    for flag in ("-exec", "-execdir"):
                        if flag in words:
                            text = " ".join(words[words.index(flag) + 1:])
                            break
                if not (EXEC.match(text) or DIRECT.match(text)):
                    continue
                scope = f"{' '.join(assignments)} {text}" if "$" in text else text
                found = direct_test(scope, names, scripts)
                if found:
                    errors.append(f"{rel}:{number} nomme un test en direct ({found}) — "
                                  f"passer par run_tests.py : {code}")
                    break

    shells = shell_scripts()
    if not shells:
        errors.append("aucun script bash sous patch/ — le garde ne vérifierait rien")
    errors += shell_syntax_errors(shells)

    for error in errors:
        print(f"KO : {error}")
    if errors:
        print(f"\n❌ liste, scripts ou workflows invalides ({len(errors)} défaut(s))")
        return 1
    print(f"✅ liste complète : {len(entries)} entrées, {len(files)} fichier(s) de test couverts, "
          f"{len(workflows)} workflow(s) sans test direct, {len(shells)} script(s) bash valides")
    return 0


def run(scopes: list[str]) -> int:
    selected = [command for _, entry_scopes, command in read_manifest()
                if set(entry_scopes) & set(scopes)]
    if not selected:
        print(f"❌ aucune entrée pour la portée {scopes}")
        return 1
    failures: list[str] = []
    for command in selected:
        print(f"\n▶ {command}", flush=True)
        result = subprocess.run(split_command(command), cwd=ROOT)
        if result.returncode != 0:
            failures.append(command)
            print(f"❌ sortie {result.returncode}", flush=True)
    print()
    if failures:
        print(f"❌ {len(failures)} test(s) en échec sur {len(selected)} :")
        for command in failures:
            print(f"   - {command}")
        return 1
    print(f"✅ {len(selected)} test(s) vert(s) pour la portée {','.join(scopes)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Liste unique des tests (patch/tests/tests.txt).")
    parser.add_argument("--check", action="store_true",
                        help="vérifie la liste, la syntaxe des scripts bash et les workflows")
    parser.add_argument("--scope", action="append", choices=SCOPES, default=[],
                        help="portée à jouer (répétable)")
    args = parser.parse_args()
    if args.check:
        status = check()
        if not args.scope or status:
            return status
    if not args.scope:
        parser.error("choisir --check, --scope, ou les deux")
    return run(args.scope)


if __name__ == "__main__":
    sys.exit(main())
