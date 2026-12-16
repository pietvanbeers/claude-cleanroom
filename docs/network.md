# Network access

**What:** a container reaches only the hosts in its allow list. You can open more
when you create the project.

**Where:** `projects/<name>/.devcontainer/allowed-domains.txt`. The default for new
projects is the same file in `tools/.template/`.

**How:** `new_project.py` asks two questions.

| Question | Default | Line added to the file |
| --- | --- | --- |
| Allow all public internet? | no | `@public-internet` |
| Internal subnets to allow | none | the subnet, e.g. `10.1.2.0/24` |

Host names are looked up again every minute, so changing CDN addresses keep
working.

To change it later, edit the file and rebuild the container. Lines you can use:

```
api.example.com          one host, port 443
git.example.com:22       one host, one port
10.1.2.0/24              a subnet, all ports and protocols
10.1.3.0/24:22           a subnet, one TCP port
@public-internet         every public address
```

`@public-internet` leaves private ranges closed. List the internal subnets you
need separately.

A project made before this change has the old `init-firewall.sh`, which doesn't
understand subnets or `@public-internet`. Copy the new one from
`tools/.template/.devcontainer/` and rebuild.
