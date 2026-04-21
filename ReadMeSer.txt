start the below timer, it will Automatically trigger the fetching log folder service

sudo nano /etc/systemd/system/router-sync.timer
sudo nano /etc/systemd/system/router-sync.service


# START
sudo systemctl start router-sync.timer

# STOP


# RESTART (if you made changes)
sudo systemctl restart router-sync.timer

# ENABLE (auto-start on boot)
sudo systemctl enable router-sync.timer

# DISABLE (don't auto-start on boot)
sudo systemctl disable router-sync.timer

# CHECK STATUS
systemctl status router-sync.timer
systemctl status router-sync.service

# VIEW LOGS
journalctl -u router-sync.service -f          # real-time
journalctl -u router-sync.service -n 50       # last 50 lines
journalctl -u router-sync.service --since "1 hour ago"









USB PRESENT STATUS Service
To modify service: sudo nano /etc/systemd/system/usb-check.service


# 1. Reload systemd to recognize the new service
sudo systemctl daemon-reload

# 2. Enable the service to start on boot
sudo systemctl enable usb-check.timer

# 3. Start the service now
sudo systemctl start usb-check.timer

# 4. Check if it's running
systemctl status usb-check.timer
```

You should see:
```
● usb-check.timer - Run USB check every 1 second
     Loaded: loaded (/etc/systemd/system/usb-check.timer; enabled; preset: enabled)
     Active: active (waiting) since ...

    
# Watch live logs
sudo journalctl -u usb-check.service -f

# View the JSON results
cat /tmp/usb_check_result.json