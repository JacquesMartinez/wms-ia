---
name: flujo-git-pr
description: Flujo de Git del proyecto: ramas, commits identificables humano/agente, Pull Requests y registro en el AI log. Úsalo al iniciar o terminar cualquier tarea que cambie archivos.
---
# Flujo Git y PR en WMS IA

## Al iniciar una tarea
git checkout develop && git pull
git checkout -b feature/<numero-issue>-<nombre-corto>

## Commits
- Pequeños y frecuentes; uno por cambio lógico.
- Formato: <tipo>(<ámbito>): <descripción en español> [agent:<nombre-del-agente>]
- Tipos: feat, fix, test, docs, refactor, chore, ci.
- Siempre agrega el trailer al final del mensaje:
  Co-Authored-By: Claude <noreply@anthropic.com>
- Autor del agente: git -c user.name="Claude Agent (<agente>)" -c user.email="agent@wms-ia.local" commit ...

## Al terminar
1. Ejecuta las pruebas; si fallan, no abras el PR.
2. git push -u origin HEAD
3. gh pr create --base develop --title "<tipo>: <resumen> (#<issue>)" --body-file - <<EOF
   (usa .github/pull_request_template.md, marca "Agente: <nombre>", incluye "Closes #<issue>")
   EOF
4. gh pr edit --add-label agent
5. Agrega una fila a specs/ai-log.md en la misma rama:
   | AAAA-MM-DD | <fase> | <agente> | <objetivo> | <resultado> | pendiente de revisión humana | <lección> |
6. Nunca hagas merge: lo hace el humano después de la revisión de code-reviewer.