import os
import json
import time
import sys
import redis
import pymongo 
from qiskit import transpile, QuantumCircuit
from qiskit_aer import AerSimulator
from qiskit.qasm3 import loads
from qiskit_ibm_runtime.fake_provider import FakeAthensV2, FakeJakartaV2, FakeBurlingtonV2

MONGO_HOST = os.getenv("MONGO_HOST", "mongo")
mongo_client = pymongo.MongoClient(f"mongodb://{MONGO_HOST}:27017/")
db = mongo_client["quantum_cloud_db"]
results_collection = db["simulation_results"]

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
QUEUE_NAME = os.getenv("QUEUE_NAME", "job_queue:QNode_1") 
BACKEND_NAME = os.getenv("BACKEND_NAME", "athens") 

print(f"[*] Worker starting setup...")
print(f"[*] Queue: {QUEUE_NAME} | Host: {REDIS_HOST}")
print(f"[*] Requested Backend: {BACKEND_NAME}")

def get_backend(name):
    name = name.lower()
    if "athens" in name:
        return FakeAthensV2()
    elif "jakarta" in name:
        return FakeJakartaV2()
    elif "burlington" in name:
        return FakeBurlingtonV2()
    else:
        return FakeAthensV2()

fake_backend = get_backend(BACKEND_NAME)
backend_simulator = AerSimulator.from_backend(fake_backend)

# Connect Redis
redis_client = redis.Redis(host=REDIS_HOST, port=6379, db=0)

def run_worker():
    print(f"[*] Worker is listening on {QUEUE_NAME}...")
    sys.stdout.flush() 

    while True:
        try:
            item = redis_client.blpop(QUEUE_NAME, timeout=0)
            
            if item:
                _, job_data_bytes = item
                job_data = json.loads(job_data_bytes)
                job_id = job_data.get('job_id')
                qasm_str = job_data.get('sub_circuits')
                shots = job_data.get('shots', 1024)
                
                print(f"\n[Worker-{BACKEND_NAME}] Processing Job: {job_id}")
                start_time = time.time()

                try:
                    circuit = loads(qasm_str)
                    isa_circuit = transpile(circuit, backend_simulator)
                    job = backend_simulator.run(isa_circuit, shots=shots)
                    result = job.result()
                    counts = result.get_counts()
                    
                    exec_time = time.time() - start_time
                    print(f"Success ({exec_time:.2f}s). Result Counts: {counts}")

                    result_record = {
                        "job_id": job_id,
                        "status": "COMPLETED",
                        "backend": BACKEND_NAME, 
                        "shots": shots,
                        "counts": counts, 
                        "execution_time": exec_time,
                    }

                    results_collection.update_one(
                        {"job_id": job_id}, 
                        {"$set": result_record}, 
                        upsert=True
                    )
                    
                except Exception as e:
                    print(f"   -> Error executing circuit: {e}")
                    error_record = {
                        "job_id": job_id,
                        "status": "FAILED",
                        "error_msg": str(e),
                        "backend": BACKEND_NAME,
                    }
                    results_collection.update_one(
                        {"job_id": job_id}, 
                        {"$set": error_record}, 
                        upsert=True
                    )

        except redis.exceptions.ConnectionError:
            print("[!] Redis connection lost. Reconnecting...")
            time.sleep(5)
        except Exception as e:
            print(f"[!] Critical Worker Error: {e}")
            time.sleep(1)

if __name__ == "__main__":
    run_worker()