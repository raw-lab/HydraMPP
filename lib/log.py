

import sys
import traceback
from io import StringIO
from pathlib import Path
import time
import socket


def get_time():
	now = time.localtime()
	return f"{now[3]}:{now[4]}:{now[5]}"


def printlog(*args, **kwargs):
	if "TMP_HYDRA" in kwargs:
		kwargs["file"] = (Path(kwargs.pop("TMP_HYDRA"))/"stdout.log").open("a")
	#print(f"HYDRA {get_time()} [{socket.gethostname()}]:\t", *args, **kwargs)
	if "file" in kwargs:
		print(f"HYDRA {get_time()} [{socket.gethostname()}]:\t", *args, **kwargs)
	else:
		print(f"HYDRA {get_time()} [{socket.gethostname()}]:\t", *args, **kwargs, file=sys.stdout)
	return


def printerr(e, TMP_HYDRA):
	io = StringIO()
	exc_type, exc_val, exc_tb = sys.exc_info()
	traceback.print_exception(exc_type, exc_val, exc_tb, file=io)
	printlog(">", "Error detected:", file=open(TMP_HYDRA/"stderr.log", "a"))
	for line in io.getvalue().splitlines():
		printlog(">", line, file=open(TMP_HYDRA/"stderr.log", "a"))
		#printlog(">", line, file=sys.stderr)
	printlog(">", file=open(TMP_HYDRA/"stderr.log", "a"))
