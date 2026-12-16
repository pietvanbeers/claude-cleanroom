# Project: {{PROJECT}}

Created on {{DATE}}. The general rules (`../CLAUDE.md`) apply too.

## Working mode

The default is **advise**. The user switches by naming a mode ("plan",
"write", "advise"). A mode applies until the user names another one.

| Mode | What you do | What you do not do |
| --- | --- | --- |
| **advise** | Investigate, explain, weigh options, recommend. | Change no files, run nothing that changes state. |
| **plan** | Write a plan to `history/YYYY-MM-DD-plan-<topic>.md`: goal, steps, risks, rollback, test. Then wait for approval. | Change nothing but that plan. |
| **write** | Carry out the agreed work and test it. Log what changed in `history/`. | Nothing beyond the task. Ask when in doubt. |

## Folders

| Folder | Contents |
| --- | --- |
| `data/` | Input with dummy values, and intermediate files. |
| `history/` | Plans, decisions and change log. |
| `output/` | Results and reports. |
| `template/` | Templates for this project. |

## Dummy values

The files in `data/` contain dummy values. The real source files and the
translate table stay on the host and are not available here. Write reports in
`output/` using the dummy values; the user translates them back on the host.

## Network

{{NETWORK}}

## Variables

Files available in this container (read-only):

{{ENV_LIST}}

Read them only when the user asks for specific variables. Never put values in
the chat, code, logs or other files. Scripts read them at run time.
