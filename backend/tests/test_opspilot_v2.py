"""Comprehensive end-to-end tests for OpsPilot AI 2.0 enterprise modules."""
import os
import tempfile
import unittest

import pyotp

# Reuse existing test env configuration when run alongside test_workflow.py
if "STATE_DIR" not in os.environ:
    _tmp = tempfile.TemporaryDirectory()
    os.environ.update(
        STATE_DIR=_tmp.name,
        DEMO="true",
        LLM_API_KEY="",
        MANAGER_PASSWORD="manager-local-5c!",
        EXECUTIVE_PASSWORD="executive-local-5c!",
        AUDIT_SECRET="demo-only-audit-key",
        WEBHOOK_SECRET="demo-only-hook-key",
    )

from fastapi.testclient import TestClient
from main import app


class OpsPilotV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = TestClient(app).__enter__()
        cls.manager_token = cls.c.post(
            "/api/login", json={"username": "manager", "password": "manager-local-5c!"}
        ).json()["token"]
        cls.manager = {"Authorization": "Bearer " + cls.manager_token}
        cls.supervisor = {
            "Authorization": "Bearer "
            + cls.c.post(
                "/api/login",
                json={"username": "supervisor", "password": "supervisor-local-5c!"},
            ).json()["token"]
        }
        cls.executive = {
            "Authorization": "Bearer "
            + cls.c.post(
                "/api/login",
                json={"username": "executive", "password": "executive-local-5c!"},
            ).json()["token"]
        }

    @classmethod
    def tearDownClass(cls):
        cls.c.__exit__(None, None, None)

    def test_cross_lingual_banglish_rag(self):
        r = self.c.post(
            "/api/rag/query",
            headers=self.manager,
            json={"query": "Amar parcel ekhono aseni, ki korbo?", "mode": "hybrid_rerank"},
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["detected_language"], "bn")
        self.assertIsNotNone(data["match"])
        self.assertEqual(data["match"]["intent"], "Track order")
        self.assertGreaterEqual(data["match"]["score"], 55)
        self.assertEqual(data["match"]["page"], 1)

    def test_multi_agent_graph_and_qa(self):
        r = self.c.post(
            "/api/tickets",
            headers=self.manager,
            json={"channel": "Chat", "text": "How do I reset my password?"},
        )
        self.assertEqual(r.status_code, 200)
        t = r.json()
        agents = [h["agent"] for h in t["agent_trace"]]
        self.assertIn("SupervisorAgent", agents)
        self.assertIn("ChatAgent", agents)
        self.assertIn("KnowledgeAgent", agents)
        self.assertIn("ComplianceAgent", agents)
        self.assertIn("QualityAgent", agents)
        self.assertIsNotNone(t["qa_score"])

        qa = self.c.get("/api/qa/reviews", headers=self.supervisor).json()
        self.assertGreaterEqual(len(qa["reviews"]), 1)
        qid = qa["reviews"][0]["id"]
        dec = self.c.post(
            f"/api/qa/reviews/{qid}/decide",
            headers=self.supervisor,
            json={"supervisor_status": "Approved", "supervisor_note": "Verified accurate"},
        )
        self.assertEqual(dec.status_code, 200)
        self.assertEqual(dec.json()["supervisor_status"], "Approved")

    def test_realtime_bengali_voice_demo_and_ws(self):
        vs = self.c.post(
            "/api/voice/sessions",
            headers=self.manager,
            json={"language": "bn", "noise_reduction": True},
        ).json()
        vid = vs["id"]

        # Step 1: Bengali complaint
        t1 = self.c.post(
            f"/api/voice/sessions/{vid}/turn",
            headers=self.manager,
            json={"utterance": "আমার অর্ডারটা এখনও ডেলিভারি হয়নি।"},
        ).json()
        self.assertEqual(t1["language"], "bn")
        self.assertEqual(t1["action"], "request_order_id")

        # Step 2: Order ID 45678 verified lookup + barge-in
        t2 = self.c.post(
            f"/api/voice/sessions/{vid}/turn",
            headers=self.manager,
            json={"utterance": "45678", "barge_in": True, "noise_floor_db": -48.0},
        ).json()
        self.assertEqual(t2["action"], "verified_order_reply")
        self.assertEqual(t2["verified_order"], "45678")
        self.assertIn("45678", t2["reply"])
        self.assertEqual(t2["barge_in_count"], 1)

        # End call & verify post-call CRM sync
        end = self.c.post(
            f"/api/voice/sessions/{vid}/end",
            headers=self.manager,
            json={"transfer": False},
        ).json()
        self.assertTrue(end["crm_synced"])
        self.assertEqual(end["status"], "completed")

        # WebSocket real-time voice turn test
        vs2 = self.c.post(
            "/api/voice/sessions",
            headers=self.manager,
            json={"language": "en"},
        ).json()
        with self.c.websocket_connect(
            f"/api/ws/voice/{vs2['id']}?token={self.manager_token}"
        ) as ws:
            conn_msg = ws.receive_json()
            self.assertEqual(conn_msg["type"], "connected")
            ws.send_json({"type": "interrupt"})
            self.assertEqual(ws.receive_json()["type"], "interrupted")
            ws.send_json({"type": "turn", "utterance": "Where is order 45679?"})
            turn_res = ws.receive_json()
            self.assertEqual(turn_res["type"], "turn_result")
            self.assertEqual(turn_res["verified_order"], "45679")
            ws.send_json({"type": "end", "transfer": True})
            ended = ws.receive_json()
            self.assertEqual(ended["status"], "transferred")

    def test_1000_case_evaluation_lab(self):
        r = self.c.post(
            "/api/eval/run",
            headers=self.manager,
            json={
                "name": "Test 1000-case benchmark",
                "model_profile": "OpsPilot-Hybrid-RAG-v2",
                "prompt_version": "v2.4-strict-citation",
                "rag_mode": "hybrid_rerank",
                "threshold": 82,
                "sample_size": 1000,
            },
        )
        self.assertEqual(r.status_code, 200)
        run = r.json()
        self.assertEqual(run["sample_size"], 1000)
        self.assertGreaterEqual(run["intent_accuracy"], 95.0)
        self.assertGreaterEqual(run["grounded_accuracy"], 95.0)
        self.assertLess(run["hallucination_rate"], 1.0)
        self.assertEqual(run["escalation_recall"], 100.0)
        self.assertGreaterEqual(run["automation_rate"], 85.0)
        self.assertGreaterEqual(run["pii_recall"], 99.0)
        self.assertLess(run["latency_p95_ms"], 3000.0)
        self.assertTrue(run["passed_targets"])

    def test_roi_calculator(self):
        r = self.c.post(
            "/api/roi/calculate",
            headers=self.manager,
            json={
                "employees": 100,
                "daily_interactions": 5000,
                "aht_minutes": 6.0,
                "working_days_per_month": 26,
                "eligible_routine_pct": 70.0,
                "routine_automation_pct": 85.0,
            },
        )
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["volume"]["automated_daily_interactions"], 2975)
        self.assertEqual(data["volume"]["gross_hours_saved_monthly"], 7735.0)
        self.assertGreater(data["financials"]["net_monthly_savings_usd"], 0)
        self.assertEqual(len(data["projection"]), 12)

    def test_training_simulator_and_predictive_ml(self):
        sc = self.c.get("/api/training/scenarios", headers=self.executive).json()
        self.assertEqual(len(sc["scenarios"]), 9)
        sess = self.c.post(
            "/api/training/start",
            headers=self.executive,
            json={"scenario_id": "bengali_customer"},
        ).json()
        r1 = self.c.post(
            f"/api/training/sessions/{sess['id']}/reply",
            headers=self.executive,
            json={"message": "আপনার অসুবিধার জন্য দুঃখিত। আমি অর্ডার #45678 যাচাই করে জানাচ্ছি।"},
        ).json()
        self.assertGreater(r1["patience"], 55)

        pred = self.c.get("/api/analytics/predictive", headers=self.manager).json()
        self.assertEqual(len(pred["forecast_24h"]), 24)
        self.assertIn("volume_forecaster", pred["models"])

        wf = self.c.get("/api/workforce", headers=self.supervisor).json()
        self.assertGreaterEqual(len(wf["roster"]), 3)

    def test_integrations_security_mfa_and_multitenancy(self):
        # All 8 integrations present + sandbox sync
        ints = self.c.get("/api/integrations", headers=self.manager).json()
        self.assertEqual(len(ints["connectors"]), 8)
        t_sync = self.c.post("/api/integrations/Freshdesk/test", headers=self.manager, json={}).json()
        self.assertTrue(t_sync["ok"])

        # Indian PII rules
        pii = self.c.post(
            "/api/security/pii-test",
            headers=self.manager,
            json={"text": "PAN ABCDE1234F Aadhaar 1234 5678 9012 UPI ananya@oksbi"},
        ).json()
        self.assertEqual(pii["count"], 3)
        self.assertIn("[PAN]", pii["redacted"])
        self.assertIn("[AADHAAR]", pii["redacted"])
        self.assertIn("[UPI]", pii["redacted"])

        # Multi-tenant isolation: Tenant 2 has Enterprise SLA SOP, Tenant 1 does not
        rag_t1 = self.c.post(
            "/api/rag/query",
            headers=self.manager,
            json={"query": "What is our enterprise SLA?", "tenant_id": 1},
        ).json()
        rag_t2 = self.c.post(
            "/api/rag/query",
            headers=self.manager,
            json={"query": "What is our enterprise SLA?", "tenant_id": 2},
        ).json()
        self.assertIsNone(rag_t1["match"])
        self.assertEqual(rag_t2["match"]["intent"], "Enterprise SLA")

        # TOTP MFA setup + verify + disable roundtrip
        setup = self.c.post("/api/auth/mfa/setup", headers=self.executive).json()
        code = pyotp.TOTP(setup["secret"]).now()
        self.assertEqual(
            self.c.post("/api/auth/mfa/verify", headers=self.executive, json={"code": code}).status_code,
            200,
        )
        # Login without MFA code must now fail
        self.assertEqual(
            self.c.post("/api/login", json={"username": "executive", "password": "executive-local-5c!"}).status_code,
            401,
        )
        # Login with valid TOTP succeeds
        self.assertEqual(
            self.c.post(
                "/api/login",
                json={"username": "executive", "password": "executive-local-5c!", "mfa_code": pyotp.TOTP(setup["secret"]).now()},
            ).status_code,
            200,
        )
        self.c.post("/api/auth/mfa/disable", headers=self.executive)

        # Prometheus + audit checkpoint export
        prom = self.c.get("/api/metrics/prometheus")
        self.assertEqual(prom.status_code, 200)
        self.assertIn("opspilot_tickets_total", prom.text)
        exp = self.c.post("/api/audit/export", headers=self.manager).json()
        self.assertTrue(exp["valid"])
