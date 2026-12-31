# 06 — C4 Container

sales-offers-api เป็นบริการเดี่ยวหนึ่งเรื่อง (Offers: ขายอะไร ราคาเท่าไร ขายที่ไหน) มีฐานข้อมูลของตัวเอง โค้ดร่วมมาจาก `platform-cellkit` 2.0.3 ที่ล็อกรุ่นไว้ ขั้นตอนธุรกิจอยู่ใน [01](01-business-process.md)

อ่านจาก commit `c3cf962` เมื่อ 2026-12-31

```mermaid
flowchart TB
  CALLER["ผู้เรียก: เว็บ, MCP, งานอัตโนมัติ (ถือ token ของตัวเอง)"]
  subgraph RW["Railway project sales-offers-api"]
    API["offers-api: FastAPI, healthcheck /health, หลับเมื่อไม่มีคนใช้"]
  end
  subgraph LOCAL["เครื่องของเจ้าของ"]
    MCP["offers-mcp: stdio"]
    DBT["offers-db: migrate, provision"]
  end
  DB[("Neon Postgres: offers, offer_prices, offer_listings, RLS ต่อ workspace")]
  EP["empire-platform: สิทธิ์ การบันทึกการทำงาน audit"]
  STRIPE["Stripe Payment Links (นอกบริการนี้)"]
  CRM["crm-income: รับผลการจ่าย"]
  CALLER -->|HTTPS, Bearer JWT| API
  MCP -->|HTTPS, token ของผู้เรียก| API
  API --> DB
  API -->|ถามสิทธิ์ก่อน, execution รอบการเขียน| EP
  DBT --> DB
  STRIPE -->|webhook| CRM
```

## ข้อมูล

| ทรัพยากร | เส้นทาง | ตาราง | กฎสำคัญ |
|---|---|---|---|
| offer | `/v1/offers` | `offers` | `slug` ไม่ซ้ำใน workspace |
| offer-price | `/v1/offer-prices` | `offer_prices` | หนึ่งราคาต่อ offer, tier, สกุลเงิน และรอบเก็บเงิน |
| offer-listing | `/v1/offer-listings` | `offer_listings` | หนึ่งรายการต่อ offer และช่องทาง |

```mermaid
erDiagram
  offer ||--o{ offer_price : "offer_id"
  offer ||--o{ offer_listing : "offer_id"
```

`offer.project_id` และ `offer.goal_id` เก็บเป็นตัวเลขเฉย ๆ ไม่มีใครตรวจว่ามีจริง ฐานข้อมูลมีตาราง `outbox` จากชุดกลาง แต่ `.railway/railway.ts` ไม่มีบริการส่ง event และ `cell.yaml` ไม่ได้ประกาศ event ของทรัพยากรใด

## เมื่อบางส่วนล่ม

| ล่ม | ผล |
|---|---|
| empire-platform | อ่านและเขียนไม่ได้ (503) เพราะไม่รู้สิทธิ์ก็ไม่ให้ผ่าน |
| ฐานข้อมูล Neon | อ่านและเขียนไม่ได้ `/readyz` ตอบ 503 แต่ `/health` ยังตอบ 200 |
| บริการนี้ทั้งตัว | ลูกค้ายังจ่ายผ่าน payment link เดิมได้ เพราะการจ่ายไม่ผ่านที่นี่ |

`/readyz` ปลุกฐานข้อมูลที่หลับอยู่ ตัวเฝ้าจึงดู `/health` และมีเพียงการตรวจรายสัปดาห์ที่ถาม `/readyz`

## ปล่อยและย้อนกลับ

งาน `deploy` ใน `ci.yml` ปล่อยด้วย `railway up` เฉพาะบน `main` เมื่อตั้ง `CD_DEPLOY` เป็น `true` และเทสต์ สแกนความปลอดภัย กับสแกน image ผ่าน แล้วรอให้ `/health` บอก commit เดียวกัน ย้อนกลับด้วยการ redeploy รุ่นก่อนใน Railway ฐานข้อมูลไม่ย้อนตามโค้ด

`.railway/railway.ts` ยังเขียนว่าปล่อยจาก GitHub โดยตรง แต่ README ระบุว่าไม่ได้ต่อทางนั้น ให้ยึด `ci.yml`

Sources: `cell.yaml`, `pyproject.toml`, `.railway/railway.ts`, `.github/workflows/ci.yml`, `migrations/`, `README.md`, `tests/test_readiness.py`
