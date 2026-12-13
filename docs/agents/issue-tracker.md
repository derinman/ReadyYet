# Issue tracker: Trello

Issues and specs for this repo live as cards on the Trello board **ReadyYet**. Use the Trello REST API through `curl`.
Credentials come from the environment: `TRELLO_API_KEY` and `TRELLO_TOKEN`. Never print, log or commit them.
If either is unset, stop and ask the user to export them; don't fall back to another tracker.

Auth query string for every call: `key=$TRELLO_API_KEY&token=$TRELLO_TOKEN`. Base URL: `https://api.trello.com/1`.

## Setup lookups (once per session)

- **Board id**: `GET /members/me/boards?fields=name,id`, then pick the board named `ReadyYet`.
- **Lists**: `GET /boards/<boardId>/lists?fields=name,id`. Lists are workflow stages (e.g. Backlog / Doing / Done). Use the board's actual list names.
- **Labels**: `GET /boards/<boardId>/labels?fields=name,id,color`. Triage roles are labels (see `triage-labels.md`).

## Conventions

- **Create an issue**: `POST /cards` with `idList=<Backlog list id>`, `name=<title>`, `desc=<markdown body>`, and `idLabels=<comma-separated label ids>`. Send the body with `--data-urlencode`.
- **Read an issue**: `GET /cards/<cardId>?fields=name,desc,idList,labels,shortUrl,closed&actions=commentCard&checklists=all`.
- **List issues**: `GET /boards/<boardId>/cards/open?fields=name,desc,idList,labels,shortUrl`, then filter by label name or list client-side.
- **Refer to a card** by its `shortUrl` (or its short link id) in prose and in other cards.
- **Sub-issues**: add a `Part of: <parent shortUrl>` line at the top of the child's description, and on the parent add the child's `shortUrl` as an item in a checklist named `Sub-issues`.
- **Blocking**: put a `Blocked by: <shortUrl>, <shortUrl>` line at the top of the child's description. A card is unblocked when every blocker is in the Done list or archived.
- **Comment**: `POST /cards/<cardId>/actions/comments` with `text=...`.
- **Apply / remove labels**: `POST /cards/<cardId>/idLabels` with `value=<labelId>` / `DELETE /cards/<cardId>/idLabels/<labelId>`. If a triage label is missing from the board, create it with `POST /boards/<boardId>/labels` (`name`, `color`).
- **Close**: post the explanation as a comment, then move the card to the Done list (`PUT /cards/<cardId>` with `idList=<Done list id>`). For `wontfix`, apply that label and archive the card (`closed=true`).

## When a skill says "publish to the issue tracker"

Create a Trello card on the ReadyYet board as above.

## When a skill says "fetch the relevant ticket"

Read the card as in **Read an issue** above.

## Wayfinding operations

Used by `/wayfinder`. The **map** is a single card labelled `wayfinder:map`. Its child cards are the tickets, tracked in a `Tickets` checklist on the map card, in map order.

- **Child ticket**: a card with `Part of: <map shortUrl>` at the top of its description and a `wayfinder:<research|prototype|grilling|task>` label.
- **Frontier query**: walk the map's `Tickets` checklist in order and take the first child that is open, has no open blocker and has no member assigned.
- **Claim**: add yourself as a member (`POST /cards/<cardId>/idMembers` with `value=<your member id>`, from `GET /members/me`) and move the card to Doing.
- **Resolve**: comment the answer, move the card to Done, tick its checklist item on the map, and add a pointer (gist + link) to the map's Decisions-so-far section.
