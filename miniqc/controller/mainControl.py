import os
import json
import redis
from flask import Flask, request, jsonify
from cuttingCircuit import analyze_and_cut

app = Flask(__name__)

# Redis Config
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = 6379
redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0)

GLOBAL_QUEUE_KEY = "job_queue:global"

@app.route('/process-circuit', methods=['POST'])
def process_circuit():
    try:
        data = request.get_json()
        job_id = data.get('job_id')
        qasm_str = data.get('qasm')
        shots = data.get('shots')

        if not qasm_str:
            return jsonify({"error": "No QASM provided"}), 400

        try:
            sub_circuits = analyze_and_cut(qasm_str,) 
        except ValueError as ve:
            return jsonify({"error": "QASM 3 Parsing Error", "details": str(ve)}), 400

        if len(sub_circuits) == 1:
            job_payload = {
                "job_id": job_id,
                "sub_id": "None",
                "type": "circuit",
                "sub_circuits": sub_circuits[0], 
                "shots": shots,
                "status": "queued_schedule"
            }
            redis_client.lpush(GLOBAL_QUEUE_KEY, json.dumps(job_payload))
            print(f"Job {job_id} pushed to Redis queue for Broker '{GLOBAL_QUEUE_KEY}'")
            return jsonify({
                    "status": "processed",
                    "sub_circuits_count": 1
                }), 200

        for index, circuit in enumerate(sub_circuits):
            job_payload = {
                "job_id": job_id,                     
                "sub_id": index,                      
                "type": "sub_circuit",
                "sub_circuits": circuit,       
                "shots": shots,
                "status": "queued_schedule"
            }
            
            redis_client.lpush(GLOBAL_QUEUE_KEY, json.dumps(job_payload))
        print(f"Job {job_id}: {len(sub_circuits)} sub-jobs pushed to Redis queue for Broker '{GLOBAL_QUEUE_KEY}'")

        return jsonify({
            "status": "processed", 
            "sub_circuits_count": len(sub_circuits)
        }), 200

    except Exception as e:
        print(f"Controller Error: {e}")
        return jsonify({
            "error": "Controller Internal Error",
            "details": str(e)
        }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)