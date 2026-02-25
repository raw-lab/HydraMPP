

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
	TMP_HYDRA = kwargs["TMP_HYDRA"]
	if "file" in kwargs:
		print(f"HYDRA {get_time()} [{socket.gethostname()}]:\t", *args, **kwargs)
	elif TMP_HYDRA.exists():
		print(f"HYDRA {get_time()} [{socket.gethostname()}]:\t", *args, **kwargs, file=open(TMP_HYDRA/"stdout.log", "a"))
	else:
		print(f"HYDRA {get_time()} [{socket.gethostname()}]:\t", *args, **kwargs, file=sys.stderr)
	return


def printerr(e, TMP_HYDRA):
	io = StringIO()
	exc_type, exc_val, exc_tb = sys.exc_info()
	traceback.print_exception(exc_type, exc_val, exc_tb, file=io)
	for line in io.getvalue().splitlines():
		printlog(">", line, file=open(TMP_HYDRA/"stderr.log", "a"))
		#printlog(">", line, file=sys.stderr)
