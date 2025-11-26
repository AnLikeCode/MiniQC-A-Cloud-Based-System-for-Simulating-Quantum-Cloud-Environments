import os
import uuid
from flask import Flask, request, jsonify
import requests
import pymongo 
from bson.json_util import dumps

app = Flask(__name__)

CONTROLLER_URL = os.getenv("CONTROLLER_URL", "http://localhost:5001")
mongo_client = pymongo.MongoClient("mongodb://mongo:27017/")
db = mongo_client["quantum_cloud_db"]
results_collection = db["simulation_results"]

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({"status": "API Gateway is running"}), 200

@app.route('/api/v1/submit-job', methods=['POST'])
def submit_job():
    """
    Request from User:
    {   
        "label": label,
        "shots": shots,
        "original_depth": depth,
        "qubits": num_qubits,
        "original_count": ops_count,
        "circuit_qasm3": qasm3_str,
    }
    """
    try:
        data = request.get_json()
        
        if not data or 'circuit_qasm3' not in data:
            return jsonify({"error": "Missing 'qasm' field in request"}), 400
        
        job_id = str(uuid.uuid4())
        
        payload = {
            "job_id": job_id,
            "qasm": data['circuit_qasm3'],
            "shots": data['shots'],
            "original_depth": data['original_depth'],
            "qubits": data['qubits'],
        }
        
        try:
            controller_endpoint = f"{CONTROLLER_URL}/process-circuit"
            response = requests.post(controller_endpoint, json=payload, timeout=60)
            
            if response.status_code == 200:
                return jsonify({
                    "status": "success",
                    "message": "Job submitted successfully",
                    "job_id": job_id
                }), 202
            else:
                return jsonify({"error": "Controller rejected job", "details": response.text}), 500
                
        except requests.exceptions.RequestException as e:
            return jsonify({"error": "Failed to connect to Controller", "details": str(e)}), 503

    except Exception as e:
        return jsonify({"error": "Internal Server Error", "details": str(e)}), 500

@app.route('/api/v1/job/<job_id>', methods=['GET'])
def get_job_result(job_id):
    try:
        record = results_collection.find_one({"job_id": job_id})
        
        if record:
            record.pop('_id', None)
            return jsonify(record), 200
        else:
            return jsonify({"status": "PENDING_OR_NOT_FOUND", "job_id": job_id}), 404

    except Exception as e:
        return jsonify({"error": "Database Error", "details": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)