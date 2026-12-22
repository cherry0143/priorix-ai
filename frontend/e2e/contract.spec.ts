// The endpoints that OpenAPI describes only as "object": check the fields the frontend reads.
import { readFileSync } from "node:fs";
import { API, expect, test } from "./helpers";

const has = (value: unknown, keys: string[]) => { for (const key of keys) expect(value, key).toHaveProperty(key); };

test("generated types match the running backend", async ({ request }) => {
  const live = await (await request.get("http://localhost:8099/openapi.json")).json(), saved = JSON.parse(readFileSync("openapi.json", "utf8"));
  expect(live.paths).toEqual(saved.paths); expect(live.components).toEqual(saved.components);
});
test("untyped responses have the documented fields", async ({ request }) => {
  const get = async (path: string) => { const r = await request.get(API + path); expect(r.ok(), path).toBe(true); return r.json(); };
  const review = await get("/emails/20");
  has(review, ["id", "email", "prediction", "current_priority", "effective", "entities", "requested_actions", "workflows", "conversation", "duplicate", "feedback_count"]);
  has(review.prediction, ["category", "department", "category_engine", "category_details", "priority", "needs_review", "review_reasons"]);
  has(review.prediction.priority, ["level", "score", "raw_score", "factors", "applied_rules", "fake_urgency", "hidden_critical", "source_priority_model"]);
  expect(Object.keys(review.prediction.priority.factors).sort()).toEqual(["business_impact", "deadline", "escalation", "follow_ups", "ml_urgency", "unresolved_duration"]);
  for (const factor of Object.values(review.prediction.priority.factors)) has(factor, ["points", "max_points", "explanation", "evidence", "enabled"]);
  has(review.entities, ["names", "organizations", "locations", "dates", "deadlines", "reference_numbers", "monetary_amounts", "email_addresses"]);
  const list = await get("/conversations?min_messages=2"); has(list.items[0], ["id", "subject", "message_count", "customer_follow_ups", "unresolved_hours", "status", "participants", "related_reference_ids"]);
  has(await get(`/conversations/${list.items[0].id}`), ["messages", "events", "as_of"]);
  has(await get("/simulation/status"), ["active", "current_time", "real_time", "simulation_started_from", "advanced_hours"]);
  has(await get("/analytics"), ["classification", "priority", "comparison", "leakage_audit_status", "leakage_audit"]); has(await get("/analytics/confusion-matrix"), ["labels", "matrix", "samples"]); has(await get("/analytics/misclassifications"), ["most_frequent", "errors", "samples"]);
});
