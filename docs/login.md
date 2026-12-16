# Claude login in containers

**What:** pass a subscription token into the container so you don't log in again
for every project.

**Where:** either an environment variable on your Mac, or `env/claude.env`.

**How:** create the token once with `claude setup-token`, in your own terminal and
not in a Claude chat. Then pick one:

| Option | Do this |
| --- | --- |
| From the host | Set `CLAUDE_CODE_OAUTH_TOKEN` in the shell that starts VS Code. |
| From `env/` | Put `CLAUDE_CODE_OAUTH_TOKEN=...` in `env/claude.env` and choose that file in `new_project.py`. |

With `claude.env`, every line in it becomes an environment variable in the
container, and the host variable is ignored. The file is also mounted read-only,
like any chosen `env/` file.

Without a token you log in by hand, as before. After a change, rebuild the
container.
