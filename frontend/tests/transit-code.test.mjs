import test from "node:test";
import assert from "node:assert/strict";

const data = new Map();
let failRequestSave = false;
globalThis.window = {
  RESCHOOL_API_URL: "http://127.0.0.1:9/api/v1",
  location: { hostname: "test" }
};
globalThis.fetch = async () => ({ ok: false });
globalThis.localStorage = {
  getItem: key => data.get(key) ?? null,
  setItem: (key, value) => {
    if (key === "reschool_item_requests" && failRequestSave) throw new Error("storage full");
    data.set(key, value);
  },
  removeItem: key => data.delete(key)
};

const { api } = await import("../js/api.js");

test("mã xuất hiện ngay sau đăng ký và giữ nguyên sau khi duyệt", async () => {
  const request = await api.createItemRequest({
    item_id: "test-item",
    item_title: "Bộ sách",
    item_category: "TEXTBOOK",
    requester_id: "test-receiver",
    giver_id: "test-giver",
    transit_code: null
  });
  assert.match(request.transit_code, /^SGK-[A-Z0-9]+$/);
  assert.equal(api.getItemRequests().find(r => r.id === request.id).transit_code, request.transit_code);
  const accepted = await api.updateRequestStatus(request.id, "ACCEPTED");
  assert.equal(accepted.transit_code, request.transit_code);
});

test("yêu cầu cũ chưa có mã được cấp mã và lưu lại", () => {
  data.set("reschool_item_requests", JSON.stringify([{
    id: "legacy", item_category: "UNIFORM", status: "PENDING", transit_code: null
  }]));
  const firstCode = api.getItemRequests()[0].transit_code;
  assert.match(firstCode, /^DP-[A-Z0-9]+$/);
  assert.equal(api.getItemRequests()[0].transit_code, firstCode);
});

test("không báo đăng ký thành công nếu mã không lưu được", async () => {
  failRequestSave = true;
  await assert.rejects(api.createItemRequest({ item_category: "TEXTBOOK" }), /Không thể lưu yêu cầu/);
  failRequestSave = false;
});
