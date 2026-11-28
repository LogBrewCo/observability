import express from "express";
import pino from "pino";

const logger = pino();
const app = express();

app.get("/orders/:id", (req, res) => {
  logger.info({ orderId: req.params.id }, "read order");
  res.json({ id: req.params.id, total: 42 });
});

app.listen(process.env.PORT ?? 3000, () => logger.info("listening"));
