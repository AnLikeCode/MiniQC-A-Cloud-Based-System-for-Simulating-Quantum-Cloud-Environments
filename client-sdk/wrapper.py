import requests

class miniqc:
    def __init__(self, server_url="http://localhost:8080"):
        self.server_url = server_url
        self.last_job_id = None

    def sendexecution(self, circuit, label="", shots=1024, observables=None):
        from qiskit.qasm3 import dumps
        num_qubits = circuit.num_qubits
        depth = circuit.depth()
        ops_count = circuit.count_ops()
        qasm3_str = dumps(circuit)

        if observables == None:
            payload = {
                "label": label,
                "shots": shots,
                "original_depth": depth,
                "qubits": num_qubits,
                "original_count": ops_count,
                "circuit_qasm3": qasm3_str,
                "estimator": False,
                "observables": observables
            }
        else:
            payload = {
                "label": label,
                "shots": shots,
                "original_depth": depth,
                "qubits": num_qubits,
                "original_count": ops_count,
                "circuit_qasm3": qasm3_str,
                "estimator": True,
                "observables": observables
            }

        try:
            response = requests.post(f"{self.server_url}/api/v1/submit-job", json=payload)
            data = response.json()
            if "job_id" in data:
                self.last_job_id = data["job_id"]
            return data
        
        except Exception as e:
            return {"status": "fail", "message": str(e)}

    def get_result(self, job_id=None):
        try:
            if job_id is None:
                job_id = self.last_job_id
            if job_id is None:
                return {"status": "fail", "message": "No job_id provided and no previous job found"}

            resp = requests.get(f"{self.server_url}/api/v1/job/{job_id}")
            return resp.json()
        except Exception as e:
            return {"status": "fail", "message": str(e)}
