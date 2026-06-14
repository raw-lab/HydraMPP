#!/bin/bash

#conda activate HydraHPP
pip install . >/dev/null


test/hydra-test.py

export METHOD=spawn
sbatch test_sbatch.sh
export METHOD=fork
sbatch test_sbatch.sh
