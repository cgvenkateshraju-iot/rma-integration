sudo systemctl status rma_manager.service

sudo systemctl status rma-frontend.service

sudo journalctl -u rma-frontend.service -f
