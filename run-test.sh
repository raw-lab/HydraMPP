#!/bin/bash

#conda activate HydraHPP
pip install . >/dev/null


#test/hydra-test.py

sbatch test_sbatch.sh
