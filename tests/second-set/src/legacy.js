const { exec, execFile } = require('child_process');
exports.find = (pool, name) => pool.query("SELECT * FROM guests WHERE name = '" + name + "'");
exports.findSafe = (pool, name) => pool.query('SELECT * FROM guests WHERE name = $1', [name]);
exports.zip = (file) => exec('zip out.zip ' + file);
exports.zipSafe = (file) => execFile('zip', ['out.zip', file]);
