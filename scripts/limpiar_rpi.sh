#!/bin/bash
# Script para limpiar caché y logs en Raspberry Pi

echo "Limpiando caché de APT..."
sudo apt clean
sudo apt autoremove -y

echo "Limpiando logs del sistema mayores a 5 días..."
sudo journalctl --vacuum-time=5d

echo "Vaciando logs activos..."
sudo truncate -s 0 /var/log/*.log /var/log/**/*.log 2>/dev/null

echo "Eliminando logs comprimidos antiguos..."
sudo rm -f /var/log/*.gz /var/log/**/*.gz 2>/dev/null

echo "¡Limpieza completada!"