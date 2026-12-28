#!/usr/bin/env bash
# Leva o manifesto alterado para uma branch própria e abre (ou atualiza) o PR para a main.
# Usa: GH_TOKEN, BRANCH e MANIFESTO.
set -euo pipefail

if git diff --quiet HEAD -- "$MANIFESTO"; then
  echo "Manifesto sem mudança em relação à main; nenhum PR."
  exit 0
fi

arquivos=$(git diff -U0 HEAD -- "$MANIFESTO" | sed -n 's/^+\([^+,][^,]*\),.*/- `\1`/p' | sort -u)
n=$(echo "$arquivos" | wc -l)
titulo="chore(dados): manifesto do SIH/SUS com $n arquivo(s) novo(s) ou alterado(s)"
corpo=$(cat <<TXT
O workflow [Atualização do SIH/SUS]($GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID) gravou no Azure e registrou no manifesto:

$arquivos

**O que conferir:** as linhas mudadas no manifesto são só destes arquivos, e o teste está verde.

**Depois do merge:** refazer a silver e a gold, para que as séries incluam os meses novos.
TXT
)

git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git switch -C "$BRANCH"
git add "$MANIFESTO"
git commit -m "$titulo"
git push --force origin "$BRANCH"    # a branch é só deste workflow

pr=$(gh pr list --head "$BRANCH" --state open --json number --jq '.[0].number // empty')
if [ -n "$pr" ]; then
  gh pr edit "$pr" --title "$titulo" --body "$corpo"
else
  gh pr create --head "$BRANCH" --base main --title "$titulo" --body "$corpo" \
    --assignee "$GITHUB_REPOSITORY_OWNER" --label enhancement
fi

# Um PR aberto pelo próprio GitHub Actions não dispara outros workflows; os testes, sim, se
# chamados. Sem isto, o check obrigatório nunca rodaria e o PR ficaria travado.
gh workflow run testes.yml --ref "$BRANCH"
