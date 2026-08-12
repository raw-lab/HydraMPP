# -*- coding: utf-8 -*-

"""hydraMPP: Module for Distributed Parallel Processing

Hydra MPP is a Python library for Distributed Parallel Processing.
DPP utilizes multiple nodes/computers to distribute workloads for
faster processing.

Currently this module is compatible as a basic stand in for Ray.
Not all features are fully implemented yet.

Possible SSH incorporation for security:
Paramiko library

Data Structure formats:

NODES: list
NODES[i]: dict
  socket: socket.socket
  address: address
  hostname: str (unique)
  num_cpus: int
  cpus: int

QUEUE: dict
key = id:int
value = list(
0	finished:bool
1	func.name:str
2	ret:obj
3	num_cpus:int
4	time_to_run:float
5	hostname:str )

packet (to client): list
0	id:int
1	func.name:str
2	args:list
3	kwargs:dict

"""

__version__ = "0.0.6"


import sys
import os
import signal
import socket
import atexit
import multiprocessing as mp
import socket
import pickle
import psutil
import time
from pathlib import Path
import re
import subprocess
import tempfile

from .log import *
from .net import *
from .client import *


## GLOBAL VARIABLES ##
#MANAGER = None
#NODES = None
#QUEUE = None


def mk_tmphydra ():
	tmp = time.localtime()
	base = Path("tmp-hydra", f"{tmp[0]}-{tmp[1]:02}-{tmp[2]:02}")
	base.mkdir(parents=True, exist_ok=True)
	prefix = f"{tmp[3]:02}.{tmp[4]:02}-"
	del tmp
	tmp_hydra = Path(tempfile.mkdtemp(dir=str(base), prefix=str(prefix)))
	return tmp_hydra



#QUEUE_LOCK = None

SLURM_CLIENTS = list()
RUNNING = False
SLURM = False
#P = None
#CURR_ID = None
WORKERS = dict()


## REMOTE PROCS ###
def worker(func_name, id, NODES, QUEUE, queue_lock, JOB_STATUS, TMP_HYDRA, args, kwargs):
	start = time.time()
	ret = None
	try:
		ret = WORKERS[func_name](*args, **kwargs)
	except Exception as e:
		printlog("ERROR PROCESS:", id, func_name)
		printlog("ERROR PROCESS:", "Check log files at:", TMP_HYDRA)
		printlog("ERROR PROCESS:", id, func_name, TMP_HYDRA=TMP_HYDRA)
		printerr(e, TMP_HYDRA)
	finally:
		with queue_lock:
			node = NODES[0]
			node['cpus'] += QUEUE[id][3]
			NODES[0] = node
			queue = QUEUE[id]
			queue[0] = True
			queue[2] = ret
			queue[4] = time.time()-start
			QUEUE[id] = queue
		JOB_STATUS.pop(id, None)
			#TODO: Save result to file for RAM conservation
			#with Path(NODES[0]['ObjectStoreSocketName'], f"{id}_{func.__name__}").open('wb') as f:
			#	pickle.dump(QUEUE[id], f)
	return


def queue_job(func_name, args, kwargs, num_cpus, NODES, QUEUE, queue_lock, JOB_STATUS, TMP_HYDRA, id):
	for i in range(0, len(NODES)):
		with queue_lock:
			node = NODES[i]
			if node['cpus'] >= num_cpus:
				node['cpus'] -= num_cpus
				NODES[i] = node
				queue = QUEUE[id]
				queue[2] = None
				queue[5] = node['hostname']
				QUEUE[id] = queue
				if i == 0:
					mp.Process(target=worker, args=[func_name, id, NODES, QUEUE, QUEUE_LOCK, JOB_STATUS, TMP_HYDRA, args, kwargs]).start()
				else:
					packet = pickle.dumps({id:[func_name, args, kwargs, num_cpus]})
					send_msg(NODES[i]['socket'], packet)
				JOB_STATUS[id] = {
					"status":"running",
					"func_name":func_name,
					"args":args,
					"kwargs":kwargs,
					"num_cpus":num_cpus,
					"node":i
				}
				return True
	return False

def main_loop(NODES, QUEUE, queue_lock, JOB_STATUS, TMP_HYDRA, address="", port=24515):
	global RUNNING
	RUNNING = True
	try:
		sock_status = socket.socket(family=socket.AF_INET, type=socket.SOCK_DGRAM)
		sock_status.bind((address, port))	
		sock_status.setblocking(False)
		printlog("Status server listening on port:", port, TMP_HYDRA=TMP_HYDRA)
	except:
		printlog("WARNING: Unable to open status listening socket, status server unavailable. Port:", port, TMP_HYDRA=TMP_HYDRA)
		sock_status = False
	max_sent = 0
	curr_id = 0

	re_add = re.compile(r'\((\d+)\)$')

	if NODES[0]['socket']:
		printlog(f"HOST INFO: Started succesfully, accepting clients")
		accepting = True
		#print("listener timeout:", NODES[0]['socket'].gettimeout())
	else:
		printlog(f"HOST INFO: Started succesfully, running locally")
		accepting = False
	hostnames = set()
	hostnames.add(socket.gethostname())
	start = time.time()
	while RUNNING:
		time.sleep(0.01)
		## Listen for connections
		#printlog(f"HOST INFO: waiting {timeout} seconds for clients", TMP_HYDRA=TMP_HYDRA)
		if accepting:
			try:
				(sock_accept, (addr, port)) = NODES[0]['socket'].accept()
				sock_accept.settimeout(0)
				printlog("HOST Accepted connection from:", addr, TMP_HYDRA=TMP_HYDRA)
				msg = sock_accept.recv(1024).decode("utf-8")
				match = re.search(r'cpus:(\d+),hostname:(.+)', msg)
				if match:
					cpus = int(match.group(1))
					hostname = match.group(2)
				else:
					printlog("HOST ERROR: bad handshake from client", TMP_HYDRA=TMP_HYDRA)
					break
				send_msg(sock_accept, f"OK:{TMP_HYDRA}".encode("utf-8"))
				d = 1
				while hostname in hostnames:
					match = re_add.search(hostname)
					if match:
						d = int(match.group(1)) + 1
						hostname = re_add.sub(f"({d})", hostname)
					else:
						hostname += "(1)"
				hostnames.add(hostname)
				NODES += [dict(
					hostname = hostname,
					address = addr,
					socket = sock_accept,
					cpus = cpus,
					num_cpus = cpus
				)]
				printlog("CLIENT CONNECTED:", hostname)
			except (socket.timeout, BlockingIOError):
				pass
			except Exception as e:
				accepting = False
				printerr("HOST ERROR: Socket error", TMP_HYDRA=TMP_HYDRA)
				printerr(e, TMP_HYDRA=TMP_HYDRA)

		## Check for finished jobs from clients
		for i in range(1, len(NODES)):
			if not is_connected(NODES[i]['socket'], TMP_HYDRA=TMP_HYDRA):
				printlog("Client disconnected:", i)
				with queue_lock:
					node = NODES[i]
					node['socket'] = None
					NODES[i] = node
			if NODES[i]['socket'] is None:
				# Node disconnected, requeue jobs
				for id in JOB_STATUS.keys():
					if JOB_STATUS[id]['node'] == i:
						with queue_lock:
							QUEUE[id] = [False, JOB_STATUS[id]['func_name'], (JOB_STATUS[id]['args'], JOB_STATUS[id]['kwargs']), JOB_STATUS[id]['num_cpus'], 0, None]
				continue
			try: msg = recv_msg(NODES[i]['socket'])
			except: msg = None
			try:
				if msg:
					(id,(func_name,ret,duration)), = pickle.loads(msg).items()
					with queue_lock:
						node = NODES[i]
						node['cpus'] += QUEUE[id][3]
						NODES[i] = node
						queue = QUEUE[id]
						queue[2] = ret
						queue[4] = duration
						queue[0] = True
						QUEUE[id] = queue
					JOB_STATUS.pop(id, None)
			except Exception as e:
				printlog("ERROR: bad message from:", NODES[i]['hostname'], TMP_HYDRA=TMP_HYDRA)
				print(e)
		
		## Queue pending jobs
		for id in QUEUE.keys():
			#skip jobs with hostname assigned
			try: #get() can remove an id partway through this loop, we don't care about that one here
				with queue_lock:
					if QUEUE[id][-1] is not None:
						continue
			except: continue
			with queue_lock:
				func_name = QUEUE[id][1]
				args,kwargs = QUEUE[id][2]
				num_cpus = QUEUE[id][3]
			if queue_job(func_name, args, kwargs, num_cpus, NODES, QUEUE, queue_lock, JOB_STATUS, TMP_HYDRA, id):
				# If job was started successfully, try for next job
				continue
			break #preserve FIFO if job didn't get started and stays in queue
		
		## Listen for status request
		try:
			if sock_status:
				msg,addr = sock_status.recvfrom(1024)
				if msg:
					now = time.localtime()
					nodes = list()
					for node in NODES:
						nodes += [dict(
							address = node['address'], hostname = node['hostname'],
							num_cpus = node['num_cpus'], cpus = node['cpus'],
							)]
					queue = dict()
					with queue_lock:
						for k,v in QUEUE.items():
							queue[k] = dict(
								finished = v[0], func_name = v[1],
								#ret = v[2],
								num_cpus = v[3], runtime = v[4], hostname = v[5]
							)
					data = pickle.dumps((now, nodes, queue))
					if len(data) > max_sent:
						max_sent = len(data)
					sock_status.sendto(data, addr)
		except socket.error: pass
		except Exception as e:
			printlog("RECV ERROR:", TMP_HYDRA=TMP_HYDRA)
			printlog(e, TMP_HYDRA=TMP_HYDRA)
	printlog("SERVER STOPPED LISTENING", max_sent, TMP_HYDRA=TMP_HYDRA)
	RUNNING = False
	if sock_status:
		sock_status.close()
	return


def worker_listen(func_name, id, sock, args, kwargs):
	start = time.time()
	ret = None
	try:
		ret = WORKERS[func_name](*args, **kwargs)
	except Exception as e:
		printlog("CLIENT ERROR REMOTE:", id, func_name, TMP_HYDRA=TMP_HYDRA)
		printlog(e, TMP_HYDRA=TMP_HYDRA)
	finally:
		packet = {id:[func_name, ret, time.time()-start]}
		send_msg(sock, pickle.dumps(packet))
	return


## CLASS ##
class Worker:
	def __init__(self, func, num_cpus=1, blocking=True):
		self.func = func
		self.def_num_cpus = num_cpus
		self.def_blocking = blocking
		self.reset()
		return
	
	def reset(self):
		self.num_cpus = self.def_num_cpus
		self.blocking = self.def_blocking
		return

	def options(self, num_cpus=None, blocking=None):
		if num_cpus is not None:
			self.num_cpus = num_cpus
		if blocking is not None:
			self.blocking = blocking
		return self

	def remote(self, *args, **kwargs):
		global MANAGER
		global NODES
		global QUEUE
		global CURR_ID
		global JOB_STATUS

		with QUEUE_LOCK:
			CURR_ID.value += 1
			id = CURR_ID.value
		if self.blocking:
			with QUEUE_LOCK:
				QUEUE[id] = [False, self.func.__name__, (args,kwargs), self.num_cpus, 0, ""]
			while True:
				time.sleep(0.01)
				if queue_job(self.func.__name__, args, kwargs, self.num_cpus, NODES, QUEUE, QUEUE_LOCK, JOB_STATUS, TMP_HYDRA, id):
					break
		else:
			with QUEUE_LOCK:
				# If not blocking, just add to the queue. No JOB_STATUS needed yet
				QUEUE[id] = [False, self.func.__name__, (args,kwargs), self.num_cpus, 0, None]
		self.reset()
		return id

## METHODS ##
def init(address="local", num_cpus=None, timeout=10, port=24515, mp_method="fork", log_to_driver=False):
	def is_ip(a,p):
		return True #TODO: Actually check for valid ip address format
	global P
	global MANAGER
	global NODES
	global QUEUE
	global RUNNING
	global CURR_ID
	global SLURM
	global QUEUE_LOCK
	global TMP_HYDRA
	global JOB_STATUS


	if RUNNING:
		printlog("WARNING: HydraMPP Already running, skipping re-init. Shutdown first, and try again")
		return True
	RUNNING = True
	if SLURM:
		if SLURM[0] == "Host":
			address, port, num_cpus, TMP_HYDRA, mp_method = SLURM
			printlog("Host started through --hydraMPP options")
			printlog("Host started through --hydraMPP options", TMP_HYDRA=TMP_HYDRA)
		else:
			address, port, num_cpus, TMP_HYDRA, mp_method = SLURM
			printlog("Client started through --hydraMPP options")
			printlog("Client started through --hydraMPP options", TMP_HYDRA=TMP_HYDRA)
	else:
		TMP_HYDRA = mk_tmphydra()

	address = address.strip().lower()

	try:
		mp.set_start_method(mp_method)
		printlog("Set start method:", mp_method)
	except:
		start_method = mp.get_start_method(allow_none=True)
		printlog("Failed to set start method, using:", start_method)


	MANAGER = mp.Manager()
	QUEUE_LOCK = mp.Lock()
	NODES = MANAGER.list()
	QUEUE = MANAGER.dict()
	JOB_STATUS = MANAGER.dict()
	CURR_ID = MANAGER.Value("i", 0)

	if not num_cpus:
		num_cpus = psutil.cpu_count()
	NODES += [dict(
		hostname = socket.gethostname(),
		num_cpus = num_cpus,
		cpus = num_cpus,
		temp = TMP_HYDRA,
		ObjectStoreSocketName = Path(TMP_HYDRA, "objects"))]
	printlog("Starting HydraMPP (Massive Parallel Processing)", f"v{__version__}")

	# Network connection
	printlog("Connecting to:", f"{address}:{port}")
	if address == "local":
		with QUEUE_LOCK:
			node = NODES[0]
			node['address'] = "local"
			node['ObjectStoreSocketName'].mkdir(parents=True, exist_ok=True)
			node['socket'] = None
			NODES[0] = node
			#NODES[0]['socket'] = Path("tmp-hydra", 'socket.txt').open('w')
	elif address == "host":
		h_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
		h_socket.settimeout(0.5)
		h_socket.bind(("", port))
		h_socket.listen(5)
		with QUEUE_LOCK:
			node = NODES[0]
			node['address'] = "host"
			node['ObjectStoreSocketName'].mkdir(parents=True, exist_ok=True)
			node['socket'] = h_socket
			NODES[0] = node
	elif is_ip(address, port):
		#Client mode
		ret = client_init(address, port, num_cpus)
		if ret:
			sock,TMP_HYDRA = ret[0],Path(ret[1])
			client_listen(sock)
		else:
			printlog("CLIENT: FAILED TO CONNECT", TMP_HYDRA=TMP_HYDRA)
		sys.exit(0)
	else:
		printlog("ERROR: address needs to be one of 'local', 'host', or an ip-address of a host to connect to.", TMP_HYDRA=TMP_HYDRA)
		return False

	atexit.register(shutdown, MANAGER, NODES, QUEUE)

	P = mp.Process(target=main_loop, args=[NODES, QUEUE, QUEUE_LOCK, JOB_STATUS, TMP_HYDRA], kwargs={"address":"", "port":port})
	P.start()
	time.sleep(0.1)
	return True


def client_listen(sock:socket.socket):
	#QUEUE = dict()

	# Listening Loop
	while is_connected(sock, TMP_HYDRA=TMP_HYDRA):
		msg = recv_msg(sock)
		if msg:
			(id,(func_name, args, kwargs, num_cpus)), = pickle.loads(msg).items()
			func = WORKERS[func_name]
			mp.Process(target=worker_listen, args=[func_name, id, sock, args, kwargs]).start()
		time.sleep(0.1)

	sock.close()

	printlog("INFO: Host disconnected")
	printlog("INFO: Host disconnected", TMP_HYDRA=TMP_HYDRA)
	printlog("INFO: Terminating program")
	printlog("INFO: Terminating program", TMP_HYDRA=TMP_HYDRA)
	return

def nodes():
	global NODES
	return NODES

def register(func):
	""" register function, a work in progress for simpler registration of worker threads
	"""
	WORKERS[func.__name__] = func
	def caller(*args, **kwargs):
		global MANAGER
		global NODES
		global QUEUE
		global CURR_ID

		num_cpus = 1
		if "num_cpus" in kwargs:
			num_cpus = kwargs['num_cpus']

		with QUEUE_LOCK:
			CURR_ID.value += 1
			id = CURR_ID.value
			QUEUE[id] = [False, func.__name__, (args, kwargs), num_cpus, 0, ""]
		while True:
			# Assuming blocking, wait until job is running and add to JOB_STATUS
			time.sleep(0.1)
			if queue_job(func.__name__, args, kwargs, num_cpus, NODES, QUEUE, QUEUE_LOCK, JOB_STATUS, TMP_HYDRA, id):
				break
		return id
	return caller

def get(id:int):
	global QUEUE
	with QUEUE_LOCK:
		if QUEUE[id][0]:
			return QUEUE.pop(id)
		else:
			return QUEUE[id]

def put(name:str, obj:tuple):
	global MANAGER
	global NODES
	global QUEUE
	global CURR_ID
	with QUEUE_LOCK:
		CURR_ID.value += 1
		id = CURR_ID.value
		QUEUE[id] = [True, name, obj, 0, 0, NODES[0]['hostname']]
	return id

def wait(queue=None, timeout=None, max=1):
	'''Waits for an item in the queue to be ready and returns a list of ready IDs and queued IDs.

	Parameters:
		queue (list): A list of IDs to check. If None, then checks all IDs in the global queue. [None]
		timeout (float): Time, in seconds, to wait for a job to be ready. If None then it blocks until a job is ready. [None]
		max (int): The maximum amount of items to return as ready [1]

	Returns:
		tuple: Two lists in a tuple (ready, pending)
	'''

	global QUEUE
	ready = list()
	if queue is None:
		queue = QUEUE.keys()
	queue = list(queue)
	start = time.time()
	while queue and len(ready) < max:
		time.sleep(0.01)
		for i in range(len(queue)):
			id = queue[i]
			with QUEUE_LOCK:
				if QUEUE[id][0]:
					ready += [queue.pop(i)]
					break
		if timeout is None:
			continue
		if time.time() > start+timeout:
			break
	return ready,queue

def remote(func):
	global WORKERS
	worker = Worker(func)
	WORKERS[func.__name__] = func
	return worker

def shutdown(MANAGER, NODES, QUEUE):
	RUNNING = True
	if not RUNNING:
		return
	RUNNING = False
	printlog("HydraMPP: Shutdown", TMP_HYDRA=TMP_HYDRA)
	for node in NODES:
		if 'socket' in node:
			try:
				node['socket'].close()
			except: pass
	try:
		P.kill()
	except: pass
	MANAGER.shutdown()
	#if self.paccept:
	#	self.paccept.kill()
	for p in mp.active_children():
		try: p.kill()
		except: pass
		try: p.close()
		except: pass
		if p.ident:
			os.kill(p.ident, signal.SIGTERM)
	time.sleep(1)
	return


### Execute commands on loading HydraMPP ###

def slurm():
	global SLURM
	global SLURM_CLIENTS
	global TMP_HYDRA

	import argparse
	parser = argparse.ArgumentParser("""
		HydraMPP optional arguments.
		Helps configure HydraMPP for SLURM use automatically.""")
	s_parser = parser.add_mutually_exclusive_group()
	s_parser.add_argument('--hydraMPP-slurm-auto', action='store_true', help=argparse.SUPPRESS)
	s_parser.add_argument('--hydraMPP-slurm', type=str, help=argparse.SUPPRESS)
	s_parser.add_argument('--hydraMPP-client', type=str, help=argparse.SUPPRESS)
	parser.add_argument('--hydraMPP-method', type=str, default="spawn", help=argparse.SUPPRESS)
	parser.add_argument('--hydraMPP-cpus', type=int, default=0, help=argparse.SUPPRESS)
	parser.add_argument('--hydraMPP-port', type=int, default=24515, help=argparse.SUPPRESS)
	parser.add_argument('--hydraMPP-temp', type=str, default="", help=argparse.SUPPRESS)
	args,argv = parser.parse_known_args()

	# clear hydra flags from sys.argv
	sys.argv = [sys.argv[0]] + argv

	if args.hydraMPP_slurm_auto:
		print("HYDRA SLURM AUTO")
		args.hydraMPP_slurm = os.environ['SLURM_JOB_NODELIST']
		if args.hydraMPP_cpus is None:
			args.hydraMPP_cpus = int(os.environ['SLURM_JOB_CPUS_PER_NODE'])

	if args.hydraMPP_slurm:
		TMP_HYDRA = mk_tmphydra()

		printlog("hydraMPP_slurm:", socket.gethostname(), TMP_HYDRA=TMP_HYDRA)
		cmd = ["scontrol", "show", "hostnames", args.hydraMPP_slurm]
		node_list = subprocess.run(cmd, stdout=subprocess.PIPE, text=True).stdout.split()
		printlog("Node list:", node_list, TMP_HYDRA=TMP_HYDRA)
		
		cmd = ["srun", "--nodes=1", "--ntasks=1", "-w", node_list[0], "hostname", "--ip-address"]
		head_ip = subprocess.run(cmd, stdout=subprocess.PIPE, text=True).stdout.strip()
		printlog("HOST IP:", head_ip, TMP_HYDRA=TMP_HYDRA)

		# Start clients
		for i in range(1, len(node_list)):
			client_args = [
				"--hydraMPP-client", head_ip,
				"--hydraMPP-cpus", str(args.hydraMPP_cpus),
				"--hydraMPP-port", str(args.hydraMPP_port),
				"--hydraMPP-temp", str(TMP_HYDRA)]
			cmd = ["srun", "--nodes=1", "--ntasks=1", "-w", node_list[i]] + sys.argv + client_args
			SLURM_CLIENTS += [subprocess.Popen(cmd,
									  stdout=open(f"{TMP_HYDRA}/{node_list[i]}.stdout", 'w'),
									  stderr=open(f"{TMP_HYDRA}/{node_list[i]}.stderr", 'w')
									  )]

		printlog(f"Setting node {node_list[0]} to host", TMP_HYDRA=TMP_HYDRA)
		SLURM = "Host", args.hydraMPP_port, args.hydraMPP_cpus, TMP_HYDRA, args.hydraMPP_method
	elif args.hydraMPP_client:
		printlog("Starting client node:", socket.gethostname())
		time.sleep(1)
		SLURM = args.hydraMPP_client, args.hydraMPP_port, args.hydraMPP_cpus, args.hydraMPP_temp, args.hydraMPP_method
		#init(address=args.hydraMPP_client)
	return

if re.search(r'--hydraMPP-', ''.join(sys.argv)):
	slurm()

if __name__ == "__main__":
	printlog("LOADING HYDRA")
	mp.freeze_support()
	mp.set_start_method("spawn")
