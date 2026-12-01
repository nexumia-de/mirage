---
type: Playbook
title: Development environment
description: Commands that work in the cloud container, the Python that has PyGObject, and the hosts the work needs.
tags: [development, tests, hosts]
generated: { by: claude-code/2.1.333, at: 2026-12-01T07:30:00Z }
---

# Setup

`bash ../phosh-toolkit/setup.sh` from the workspace. On Ubuntu 24.04
`python3` may be newer than the Python PyGObject is built for; use
`/usr/bin/python3.12`. The tests also need `gir1.2-soup-3.0` and
`gir1.2-secret-1` (the feedback dialog).

# Tests

```sh
xvfb-run -a /usr/bin/python3.12 -m pytest -q
```

From the source tree the shared package comes from the sibling checkout
(`tests/conftest.py`, `PYTHONPATH=../phosh-toolkit/lib`).

# Hosts

The scaffold needs none beyond GitHub and the package registries. The
map (M1) will need `tile.openstreetmap.org`; GeoClue's source was read
from `gitlab.freedesktop.org`.
