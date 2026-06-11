#!/bin/bash

#SBATCH --job-name=Hydra
#SBATCH --exclusive
#SBATCH --nodes=3
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=1G
#SBATCH --time=0-1
#SBATCH -o slurm-%x-%j.out

#############
# README
# 

if [ -z "$SLURM_CPUS_ON_NODE" ]
then
	SLURM_JOBID=0
	SLURM_JOB_NAME=NFixDB-Workflow
	SLURM_JOB_NODELIST=$(hostname)
	SLURM_NTASKS=1
	SLURM_NNODES=1
	SLURM_CPUS_ON_NODE=10
	SLURM_CPUS_PER_TASK=1
	SLURM_SUBMIT_DIR=$(pwd)
fi

echo "====================================================="
echo "Start Time  : $(date)"
echo "Submit Dir  : $SLURM_SUBMIT_DIR"
echo "Job ID/Name : $SLURM_JOBID / $SLURM_JOB_NAME"
echo "Node List   : $SLURM_JOB_NODELIST"
echo "Num Tasks   : $SLURM_NTASKS total [$SLURM_NNODES nodes @ $SLURM_CPUS_ON_NODE CPUs/node With $SLURM_CPUS_PER_TASK CPUs/task]"
echo "======================================================"
echo ""

SECONDS=0
export PYTHONUNBUFFERED=1

CPUS=$SLURM_CPUS_PER_TASK

echo "======================================================"
echo "Running test script with HydraMPP"
echo "$(date)"
echo "======================================================"

min=1024
max=49151
port=$(( RANDOM % (max - min + 1) + min ))
echo "PORT " $port

command time test/hydra-test.py --hydraMPP-slurm-auto --hydraMPP-cpus $CPUS --hydraMPP-port $port --hydraMPP-method fork


echo ""
echo "======================================================"
echo "End Time   : $(date)"
echo "Run Time   : $SECONDS seconds"
echo "======================================================"
echo ""

