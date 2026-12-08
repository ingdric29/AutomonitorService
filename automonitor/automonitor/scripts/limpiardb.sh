#!/bin/bash

# --- CONFIGURACIÓN ---
DB_NAME="dbdevlog"
TABLE_NAME="tbvalores"
UMBRAL_DISCO=80          # Porcentaje de disco que dispara la limpieza profunda
DIAS_MINIMOS_CONSERVAR=30 # Garantía: nunca borrar datos con menos de 30 días
CHUNK_SIZE=100000        # Tamaño del lote para evitar bloqueos
LOG_FILE="/var/log/limpiar_tbvalores.log"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

# 1. Evaluar uso de disco en la partición raíz (/)
USO_DISCO=$(df / | awk 'NR==2 {print $5}' | sed 's/%//')
log "Uso actual de disco: ${USO_DISCO}%"

# 2. Definir ventana de conservación dinámica
DIAS_A_CONSERVAR=$DIAS_MINIMOS_CONSERVAR

if [ "$USO_DISCO" -ge "$UMBRAL_DISCO" ]; then
    log "¡ALERTA! El almacenamiento superó el umbral del ${UMBRAL_DISCO}%. Ajustando política de limpieza."
    # Mantiene los 30 días mínimos de seguridad
    DIAS_A_CONSERVAR=$DIAS_MINIMOS_CONSERVAR
else
    # Si hay espacio suficiente, se pueden conservar por ejemplo 60 días
    DIAS_A_CONSERVAR=60
fi

log "Se eliminarán registros anteriores a $DIAS_A_CONSERVAR días..."

# 3. Borrado optimizado por lotes (sin ORDER BY)
TOTAL_ELIMINADOS=0
while true; do
    AFECTADOS=$(sudo mysql "$DB_NAME" -sN -e "
        DELETE FROM $TABLE_NAME 
        WHERE timedate < NOW() - INTERVAL $DIAS_A_CONSERVAR DAY 
        LIMIT $CHUNK_SIZE; 
        SELECT ROW_COUNT();
    ")
    
    if [ "$AFECTADOS" -eq 0 ] || [ -z "$AFECTADOS" ]; then
        break
    fi
    
    TOTAL_ELIMINADOS=$((TOTAL_ELIMINADOS + AFECTADOS))
    log "Lote eliminado: $AFECTADOS filas. (Acumulado: $TOTAL_ELIMINADOS)"
    sleep 0.2
done

log "Proceso de borrado finalizado. Total registros eliminados: $TOTAL_ELIMINADOS"

# 4. Desfragmentar solo si se eliminó un volumen significativo de datos (> 500k filas)
if [ "$TOTAL_ELIMINADOS" -gt 500000 ]; then
    log "Iniciando OPTIMIZE TABLE para recuperar espacio físico..."
    sudo mysql "$DB_NAME" -e "OPTIMIZE TABLE $TABLE_NAME;"
    log "Optimización completada con éxito."
fi
