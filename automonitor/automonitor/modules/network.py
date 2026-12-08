import psutil
import logging

logger = logging.getLogger(__name__)

def get_interface_type(name):
    if name.startswith("eth"):
        return "ethernet"
    elif name.startswith("wlan"):
        return "wifi"
    elif name.startswith("lo"):
        return "loopback"
    return "unknown"

def get_network_interfaces():
    interfaces = []

    try:
        addrs = psutil.net_if_addrs()
        stats = psutil.net_if_stats()

        for iface, addr_list in addrs.items():
            mac = None
            ipv4 = None
            netmask = None
            broadcast = None

            for addr in addr_list:
                if addr.family.name == 'AF_LINK':
                    mac = addr.address
                elif addr.family.name == 'AF_INET':
                    ipv4 = addr.address
                    netmask = addr.netmask
                    broadcast = addr.broadcast

            iface_data = {
                "name": iface,
                "type": get_interface_type(iface),
                "mac_address": mac,
                "ip_address": ipv4,
                "netmask": netmask,
                "broadcast": broadcast,
                "is_up": stats[iface].isup if iface in stats else False,
                "speed": stats[iface].speed if iface in stats else None,
            }

            interfaces.append(iface_data)

    except Exception as e:
        logger.error(f"Error obteniendo interfaces: {e}")

    return interfaces