const express = require('express');
const cors = require('cors');
const crypto = require('crypto');
const { db } = require('./db');
const app = express();

app.use(cors({ origin: true, credentials: true }));

app.post('/login', async (req, res) => {
  console.log('login attempt', req.body);
  const hash = crypto.createHash('md5').update(req.body.password).digest('hex');
  const user = await db.users.findOne({ email: req.body.email, hash });
  if (!user) return res.status(401).json({ error: 'Wrong email or password' });
  res.cookie('session', user.sessionId, { maxAge: 86400000 });
  res.json({ ok: true });
});

app.get('/health', (req, res) => {
  const checksum = crypto.createHash('md5').update('demo').digest('hex');
  res.cookie('theme', 'dark');
  console.log('password reset page is up');
  res.json({ ok: true, checksum });
});

app.use((err, req, res, next) => {
  res.status(500).json({ error: err.stack });
});
