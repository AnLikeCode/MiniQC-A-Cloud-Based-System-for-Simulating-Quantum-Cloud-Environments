import os
import json
import time
import redis
import sys

# Redis Cofig
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = 6379
redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0)

# Queues
GLOBAL_QUEUE = "job_queue:global"
AVAILABLE_NODES = ["QNode_1", "QNode_2", "QNode_3"]

def check_constraints(job_data, node_name):
    """
    Function to check constraints.
    """
    # Currently, it temporarily always returns True
    return True

# Strategy 1: Selecting the Node with the Shortest Queue
def get_best_node():
    """
    Least Loaded
    """
    best_node = None
    min_queue_len = float('inf')

    for node in AVAILABLE_NODES:
        queue_name = f"job_queue:{node}"
        try:
            queue_len = redis_client.llen(queue_name)
            if queue_len < min_queue_len:
                min_queue_len = queue_len
                best_node = node
        except Exception:
            continue 
            
    return best_node

# Strategy 2: Random Node Selection
def get_random_node():
    import random
    valid_nodes = []
    for node in AVAILABLE_NODES:
        queue_name = f"job_queue:{node}"
        try:
            redis_client.llen(queue_name)
            valid_nodes.append(node)
        except Exception:
            continue

    if not valid_nodes:
        return None  

    return random.choice(valid_nodes)

def start_broker():
    print(f"Broker started. Listening on {GLOBAL_QUEUE}...")
    
    while True:
        try:
            item = redis_client.blpop(GLOBAL_QUEUE, timeout=0)
            
            if item:
                queue_name, job_data_bytes = item
                job_data = json.loads(job_data_bytes)
                job_id = job_data.get('job_id')
                job_type = job_data.get('type')
                
                print(f"\n[Broker] Received Job: {job_id}, Type: {job_type}")

                target_node = get_random_node()
                if target_node and check_constraints(job_data, target_node):
                    target_queue = f"job_queue:{target_node}"
                    job_data['status'] = 'queued_execute'
                    redis_client.lpush(target_queue, json.dumps(job_data)) # Push to it's queuing
                    
                else:
                    print(f"[Warning] Routing failed for Job {job_id} (No node or Constraints). Re-queueing...")
                    job_data['status'] = 'reschedule'
                    # Push Back to the Global Queue
                    redis_client.lpush(GLOBAL_QUEUE, json.dumps(job_data))
                    time.sleep(1)

        except redis.exceptions.ConnectionError:
            time.sleep(5)
        except Exception as e:
            print(f"Unexpected Error: {e}")
            time.sleep(1)

if __name__ == "__main__":
    sys.stdout.flush()
    start_broker()