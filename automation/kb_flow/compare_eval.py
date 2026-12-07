"""Vérifie qu'une base candidate ne fait pas régresser l'assistant par rapport au score de référence.

Le jeu de test est fixe : il ne contient pas les questions du nouveau sujet, donc un ajout utile laisse
le score à peu près inchangé. On exige seulement l'absence de régression (baisse au plus
KB_FLOW_MAX_DROP, 0,01 par défaut) ; l'utilité du sujet est jugée par la revue humaine sur Telegram.

Usage : compare_eval.py <eval-candidate.json> <baseline.json> [rapport.md]
"""

import json
import os
import sys
from pathlib import Path

DEFAULT_MAX_DROP = 0.01


def compare(new_score: float, old_score: float, max_drop: float) -> tuple[bool, str]:
    delta = new_score - old_score
    if delta < -max_drop:
        return False, f"régression de {-delta:.4f} (tolérance {max_drop:.4f}) : refus de promotion"
    return True, f"pas de régression (écart {delta:+.4f}, tolérance {max_drop:.4f}) : fusion manuelle possible"


def main() -> int:
    if len(sys.argv) not in (3, 4):
        raise SystemExit("Usage: compare_eval.py <candidate-eval.json> <baseline.json> [report.md]")
    candidate = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    baseline = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    max_drop = float(os.environ.get("KB_FLOW_MAX_DROP", DEFAULT_MAX_DROP))
    new_score = float(candidate["metrics"]["score"])
    old_score = float(baseline["score"])
    ok, verdict = compare(new_score, old_score, max_drop)

    report = "\n".join([
        f"### KB-Flow : {'✅ évaluation réussie' if ok else '❌ évaluation refusée'}",
        "",
        "| | Score |",
        "|---|---|",
        f"| Référence ({baseline['label']}) | {old_score:.4f} |",
        f"| Candidat ({candidate['label']}) | {new_score:.4f} |",
        "",
        f"Résultat : {verdict}.",
    ])
    print(report)
    if len(sys.argv) == 4:
        Path(sys.argv[3]).write_text(report + "\n", encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(report + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
