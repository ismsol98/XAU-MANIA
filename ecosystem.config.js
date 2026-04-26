// PM2 Ecosystem Configuration for XAU MANIA
// Usage: pm2 start ecosystem.config.js
module.exports = {
  apps: [
    {
      name: "xau-mania",
      script: "venv/bin/python",
      args: "main.py",
      cwd: __dirname,
      interpreter: "none",
      autorestart: true,
      watch: false,
      max_memory_restart: "200M",
      env: {
        NODE_ENV: "production",
      },
      // Logging
      log_date_format: "YYYY-MM-DD HH:mm:ss",
      error_file: "logs/pm2-error.log",
      out_file: "logs/pm2-out.log",
      merge_logs: true,
      // Restart policy
      restart_delay: 5000,
      max_restarts: 10,
      min_uptime: "10s",
    },
  ],
};
