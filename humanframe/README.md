# Test FRED in HumanFrame Studio

Run the unit suite from the repository root with
`python -m unittest discover -s tests` in the project environment.
For a local preview, run `python humanframe/app.py` in the same environment and
open `http://127.0.0.1:8123/app`. Check readiness at `/api/robot-state`.
The head display is served on the same port at `/head`.

Build the simulator ZIP from the repository root using the HumanFrame Core checkout.

```bash
bash humanframe/package.sh ../humanframe-core /tmp/dementia-care-robot.zip
```

Increment the version in `humanframe/humanframe.json` before uploading an update.
The app ID is `dementia-care-robot`, so it appears separately from `fred-companion`.
The generated ZIP includes the Python source and bundled UI assets. The launcher
uses disposable data and FRED's offline conversation mode, with no Pico connection.
Use synthetic data on the shared simulator. For the initial smoke test, type a
greeting, open Activities and try picture matching, then verify that the head
display loads at `/head`.

1. In Studio, open **Applications → Upload application** and choose **Upload and validate**.
2. Select the new version and deploy it to **Shared Simulator**.
3. Open **Robots → Shared Simulator → Manage installed applications**, launch FRED,
   and open **Application** or **Native display**. Check app logs or deployment
   output if launch fails. Return the simulator to Home when finished.
4. For a physical release, give a Studio administrator the reviewed version and
   deployment ID. A physical release needs its own hardware configuration and
   tests. See [Pi 5 setup](../deploy/pi5/README.md) and [hardware](../docs/HARDWARE.md).

Open the team’s Studio Getting started page over Tailscale.
