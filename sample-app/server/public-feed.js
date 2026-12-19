module.exports = function feed(req, res) {
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.json({ items: ['Opening hours', 'Holiday closures'] });
};
