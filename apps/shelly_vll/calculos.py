
import numpy as np


def calcular_sistema_trifasico(
    Va, Vb, Vc,
    Ia, Ib, Ic,
    FPa, FPb, FPc
):
    """
    Calcula los voltajes de línea, los promedios de corriente
    y el promedio del factor de potencia de las tres fases.
    """

    # Cálculo de voltajes de línea
    vab = np.sqrt(Va**2 + Vb**2 + Va*Vb)
    vbc = np.sqrt(Vb**2 + Vc**2 + Vb*Vc)
    vca = np.sqrt(Vc**2 + Va**2 + Vc*Va)

    # Promedios de voltaje y corriente
    v_ll_prom = (vab + vbc + vca) / 3
    i_prom = (Ia + Ib + Ic) / 3

    # Promedio del factor de potencia
    fp_prom = (FPa + FPb + FPc) / 3

    return {
        "rVoltajeAB": round(float(vab), 2),
        "rVoltajeBC": round(float(vbc), 2),
        "rVoltajeCA": round(float(vca), 2),
        "rVoltajeLL": round(float(v_ll_prom), 2),
        "rCorrienteProm": round(float(i_prom), 2),
        "rFPTotal": round(float(fp_prom), 3)
    }
