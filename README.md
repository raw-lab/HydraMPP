# 🐉 HydraMPP

### *Lightweight, many-headed parallel processing — from your laptop to the whole cluster.*

<div align="center">

![Python](https://img.shields.io/badge/Python-3.6%2B-blue?logo=python&logoColor=white)
![PyPI](https://img.shields.io/pypi/v/hydraMPP?logo=pypi&logoColor=white)
![Conda](https://img.shields.io/conda/vn/conda-forge/hydrampp?logo=anaconda&logoColor=white)
[![Downloads PePY overall](https://static.pepy.tech/badge/hydrampp)](https://pepy.tech/projects/hydrampp)
[![Downloads PePy monthly](https://static.pepy.tech/badge/hydrampp/month)](https://pepy.tech/project/hydrampp)
[![Downloads PePy weekly](https://static.pepy.tech/badge/hydrampp/week)](https://pepy.tech/project/hydrampp)
![License](https://img.shields.io/badge/license-CC_BY--NC_4.0-blue)
![Build](https://img.shields.io/github/actions/workflow/status/raw-lab/HydraMPP/python.yml?branch=main)
![Platform](https://img.shields.io/badge/platform-linux%20%7C%20macOS-success)
![Dependencies](https://img.shields.io/badge/deps-psutil%20only-purple)
![Bioinformatics](https://img.shields.io/badge/domain-bioinformatics-green)

### ⚡ Ray-like API • 🧵 multiprocessing core • 🌐 Multi-node • 🧮 Native SLURM • 🪶 Featherweight

</div>

---

# 🔬 What is HydraMPP?

**HydraMPP** (Hydra **M**assive **P**arallel **P**rocessing) is a high-performance Python library for **distributed parallel processing**. It scales the *same code* seamlessly from:

* 💻 A single laptop
* 🖥️ A multi-core workstation
* 🌍 A multi-node HPC cluster

Built for **simplicity**, **portability**, and **near-zero dependencies**, HydraMPP gives you a familiar `@remote` / `.remote()` programming model without dragging in a heavyweight runtime — `psutil` and the Python standard library are all it needs.

---

# ✨ Features

<table>
<tr>
<td width="50%">

## 🧵 Parallel Execution

* Familiar `@hydraMPP.remote` decorator
* Non-blocking `.remote()` task submission
* Per-call `.options(num_cpus=N)`
* Automatic CPU detection via `psutil`
* CPU-aware queueing and dispatch
* Pure-Python worker spawning

</td>
<td width="50%">

## 🌐 Distributed Computing

* Single machine → multi-node cluster
* TCP socket transport with length framing
* `pickle`-based object passing
* Native SLURM auto-configuration
* Live UDP status monitor
* Three modes: local • host • client

</td>
</tr>
</table>

---

# ⚡ Why HydraMPP?

| Feature                                   | HydraMPP |
| ----------------------------------------- | :------: |
| 🪶 Featherweight (`psutil` + stdlib only) |    ✅     |
| 🧬 Ray-style API (`@remote` / `.remote`)  |    ✅     |
| 💻 Laptop → 🌍 cluster, same code         |    ✅     |
| 🧮 Native SLURM auto-wiring               |    ✅     |
| 📡 Built-in live status monitor           |    ✅     |
| 📦 PyPI **and** conda-forge               |    ✅     |
| 🔍 Small, readable, auditable codebase    |    ✅     |
| 🐍 Pure Python, no native build step      |    ✅     |

---

# 🧱 Architecture

```mermaid
flowchart LR
    A["Your Python Script"] -->|"remote tasks"| B["HydraMPP Driver"]
    B --> C["Shared Job Queue"]
    C --> D["Scheduler (main_loop)"]
    D -->|"local"| E["Worker Processes"]
    D -->|"TCP + pickle"| F["Client Node 1"]
    D -->|"TCP + pickle"| G["Client Node N"]
    H["hydra-status.py"] -. "UDP" .-> D
```

---

# 🐉 Tech Stack

| Component           | Technology              |
| ------------------- | ----------------------- |
| Language            | Python ≥ 3.6            |
| Parallelism         | `multiprocessing`       |
| Resource detection  | `psutil`                |
| Networking          | TCP sockets (`struct` framing) |
| Serialization       | `pickle`                |
| Cluster integration | SLURM (`scontrol` / `srun`) |
| Status monitor      | UDP datagram            |
| CLI helper          | `argparse`              |

---

# 🚀 Installation

## 1️⃣ From PyPI

```bash
pip install hydraMPP
```

No admin rights? Install into your home folder:

```bash
pip install --user hydraMPP
```

---

## 2️⃣ From conda-forge

```bash
conda install -c conda-forge hydraMPP
```

---

## 3️⃣ From source

```bash
git clone https://github.com/raw-lab/HydraMPP
cd HydraMPP
pip install .
```

---

# ⚡ Quick Start

```python
import time
import hydraMPP


# 1️⃣ Tag any function you want to run in parallel
@hydraMPP.remote
def slow_square(x, seconds=1):
    time.sleep(seconds)
    return x * x


def main():
    # 2️⃣ Initialize (local mode, auto-detect CPUs)
    hydraMPP.init()

    # 3️⃣ Fire off jobs — submission is non-blocking, returns a job id
    jobs = [slow_square.remote(i) for i in range(20)]

    # 4️⃣ Request more resources for a heavier task
    jobs.append(slow_square.options(num_cpus=4).remote(99))

    # 5️⃣ Drain results as they finish
    ready, pending = hydraMPP.wait(jobs)
    while pending:
        for job in ready:
            result = hydraMPP.get(job)
            print(f"{result[1]} -> {result[2]}")   # func name -> return value
        ready, pending = hydraMPP.wait(pending)

    hydraMPP.shutdown()


if __name__ == "__main__":
    main()
```

---

# 🌐 Running Modes

HydraMPP runs in **three modes**, selected by the `address` argument to `init()`:

| Mode       | How to start                                             | Role                              |
| ---------- | -------------------------------------------------------- | --------------------------------- |
| 💻 local   | `hydraMPP.init()`                                        | Single machine, all CPUs local    |
| 🖥️ host    | `hydraMPP.init(address="host", port=24515)`              | Coordinator that accepts clients  |
| 🛰️ client  | `hydraMPP.init(address="10.0.0.5", port=24515)`          | Worker node that joins a host     |

```python
# Coordinator (host) — waits for clients to connect
hydraMPP.init(address="host", port=24515, timeout=10)

# Worker (client) — connects to the host and offers its CPUs
hydraMPP.init(address="10.0.0.5", port=24515, num_cpus=36)
```

---

# 📚 API Reference

| Function                                       | Description                                            |
| ---------------------------------------------- | ------------------------------------------------------ |
| `hydraMPP.init(address, num_cpus, ...)`        | Start HydraMPP in local / host / client mode           |
| `@hydraMPP.remote`                             | Tag a function for parallel execution                  |
| `func.remote(*args, **kwargs)`                 | Queue a tagged function; returns a **job id**          |
| `func.options(num_cpus=N).remote(...)`         | Set per-call resource options                          |
| `hydraMPP.wait(queue, timeout, max)`           | Split a job list into `(ready, pending)`               |
| `hydraMPP.get(id)`                             | Retrieve a finished job's result record                |
| `hydraMPP.put(name, obj)`                      | Place an object into the queue as a finished result    |
| `hydraMPP.nodes()`                             | List the connected nodes                               |
| `hydraMPP.shutdown()`                          | Tear down workers and the manager                      |

### 📋 `get()` result record

`hydraMPP.get(id)` returns a record describing the job. Fields are accessible by index:

| Index | Field        | Meaning                                  |
| :---: | ------------ | ---------------------------------------- |
|   0   | `finished`   | `bool` — whether the job has completed   |
|   1   | `func_name`  | name of the executed function            |
|   2   | `ret`        | the function's return value              |
|   3   | `num_cpus`   | number of CPUs the job used              |
|   4   | `runtime`    | wall-clock run time, in seconds          |
|   5   | `hostname`   | node the job ran on                      |

---

# 📡 Status Monitor

A helper script is included to inspect a running HydraMPP cluster over UDP.

```bash
usage: hydra-status.py [-h] [address] [port]

positional arguments:
  address     Address of the HydraMPP server [127.0.0.1]
  port        Port to connect to [24515]

options:
  -h, --help  show this help message and exit
```

It prints connected clients, available CPUs, and queued jobs, then exits. For continuous monitoring, wrap it with `watch`:

```bash
watch -n1 hydra-status.py localhost
```

---

# 🧮 SLURM Integration

HydraMPP can auto-configure host and client nodes inside a SLURM allocation. Just add `--hydraMPP-slurm $SLURM_JOB_NODELIST` to your program's invocation and HydraMPP wires up the cluster for you.

> 💡 Call `hydraMPP.init()` **after** all functions have been tagged with `@hydraMPP.remote`.
> Use `--hydraMPP-cpus` to set CPUs per node; `0` or omitted lets HydraMPP guess.

```bash
#!/bin/bash
#SBATCH --job-name=My_Slurm_Job
#SBATCH --nodes=3
#SBATCH --tasks-per-node=1
#SBATCH --cpus-per-task=36
#SBATCH --mem=100G
#SBATCH --time=1-0
#SBATCH -o slurm-%x-%j.out

echo "====================================================="
echo "Start Time  : $(date)"
echo "Submit Dir  : $SLURM_SUBMIT_DIR"
echo "Job ID/Name : $SLURM_JOBID / $SLURM_JOB_NAME"
echo "Node List   : $SLURM_JOB_NODELIST"
echo "Num Tasks   : $SLURM_NTASKS total [$SLURM_NNODES nodes @ $SLURM_CPUS_ON_NODE CPUs/node]"
echo "====================================================="

path/to/program.py --custom-args \
    --hydraMPP-slurm $SLURM_JOB_NODELIST \
    --hydraMPP-cpus  $SLURM_CPUS_ON_NODE
```

---

# 📄 License

**Creative Commons Attribution-NonCommercial (CC BY-NC 4.0)**

See the `LICENSE` file for details.

---

# 📖 Citation

If you use **HydraMPP** in published work, please cite:

```text
Figueroa III JL, White III RA. 2026
HydraMPP: A lightweight library for distributed massive parallel processing in Python - threading at scale. BioRxiv
```

---

# 🤝 Contributing

We welcome:

* 🧵 Scheduling and dispatch improvements
* 🌐 Networking and fault-tolerance enhancements
* 🔐 Authentication / transport security
* 📡 Status-monitor features
* 🧪 Tests and benchmarks

Pull requests and issues are encouraged.

---

# 📞 Support

* 🐛 **Issues:** [HydraMPP Issues](https://github.com/raw-lab/HydraMPP/issues)
* 📧 **Contact:**
  * [Dr. Richard Allen White III](mailto:rwhit101@uncc.edu)
  * [Jose Luis Figueroa III](mailto:jlfiguer@uncc.edu)

  If you have any questions or feedback, please feel free to get in touch by email. </br>

---

<div align="center">

# 🐉 HydraMPP

### *Lightweight. Distributed. Parallel.*

Built with ❤️ in Python.

</div>
