# -*- coding: utf-8 -*-
"""
Punzonado - lectura, limpieza y armado de matrices
"""

#%% Loading modules / Cargando modulos

'pip install ezdxf'

import pandas as pd
import numpy as np
from pathlib import Path
import re
import math


#%% Cargando archivos

# Coordenadas
Coord = "coordenadas"

# Conectividad de barras
Conec = "geometria"

# Secciones
Sec = "predimensionado"

# Esfuerzos / Fuerzas internas
Esf = "Fuerzas_internas"

# Resistencia a la compresion del hormigon
HA=[25]
yc=1.5

# Resistencia del acero de refuerzo
Fy=500                                                                         # MPa
ys=1.15

# Dimension de columna minima (cm)
Colmin=30

# Multiplos (cm) para secciones de pilares
mult=5

# Recubrimiento mecánico en losas (cm)
r=3


#%% Funcion para leer datos de Excel

def resolver_excel(nombre_archivo):
    ruta = Path(nombre_archivo)
    if ruta.suffix.lower() in (".xls", ".xlsx"):
        if ruta.is_file():
            return ruta
        raise FileNotFoundError(f"No se encuentra {ruta}")
    for ext in (".xlsx", ".xls"):
        candidato = ruta.with_suffix(ext)
        if candidato.is_file():
            return candidato
    raise FileNotFoundError(f"No se encuentra {ruta}.xls ni {ruta}.xlsx")


def indice_columna(encabezados, nombre):
    def normalizar(texto):
        return re.sub(r"\s+", "", str(texto)).casefold().replace("β", "beta")
    coincidencias = [i for i, titulo in enumerate(encabezados)
                     if normalizar(titulo) == normalizar(nombre)]
    if len(coincidencias) != 1:
        raise ValueError(f"Se esperaba una columna {nombre!r}. Encabezados: {list(encabezados)}")
    return coincidencias[0]


def leer(nombre_archivo, devolver_encabezados=False):

    # Leer archivo Excel como texto
    ruta = resolver_excel(nombre_archivo)
    motor = "xlrd" if ruta.suffix.lower() == ".xls" else "openpyxl"
    print("Leyendo:", ruta)
    datos_excel = pd.read_excel(ruta, sheet_name=0, dtype=str, engine=motor)
    # Eliminar columnas completamente vacias
    if not devolver_encabezados:
        datos_excel = datos_excel.dropna(axis=1, how="all")
    # Cantidad de filas y columnas
    numero_filas = len(datos_excel)
    numero_columnas = len(datos_excel.columns)
    # Crear matriz vacia
    matriz = np.empty((numero_filas, numero_columnas), dtype=object)
    # Recorrer columnas
    for j in range(numero_columnas):
        # Recorrer filas
        for i in range(numero_filas):
            valor = datos_excel.iloc[i, j]
            # Celda vacia
            if pd.isna(valor):
                matriz[i, j] = None
            else:
                valor = str(valor).strip()
                # Intentar convertir a numero
                try:
                    valor = valor.replace(",", ".")
                    matriz[i, j] = float(valor)
                except ValueError:
                    # Si no es numero, conservar como texto
                    matriz[i, j] = valor
    if devolver_encabezados:
        return matriz, list(datos_excel.columns)
    return matriz


#%% Cargando coordenadas

coordenadas = leer(Coord)

# # Limpiando nodos

# i = 0
# while i < len(coordenadas[:,0]):
#     if coordenadas[i,4] != "xyzxyz":
#         coordenadas = np.delete(coordenadas, i, axis=0)
#     else:
#         i = i + 1

print("\nCOORDENADAS")
print("Dimensiones:", coordenadas.shape)


#%% Cargando conectividad

conectividad = leer(Conec)

print("\nCONECTIVIDAD")
print("Dimensiones:", conectividad.shape)

# Eliminando barras sin nombre

n_barras_inicial = len(conectividad)

conectividad = conectividad[np.array([nombre is not None and str(nombre).strip() != ""for nombre in conectividad[:,1]])]

print("\nLIMPIEZA DE BARRAS SIN NOMBRE")
print("Barras eliminadas:", n_barras_inicial - len(conectividad))
print("Barras restantes:", len(conectividad))


#%% Cargando secciones

secciones, encabezados_sec = leer(Sec, devolver_encabezados=True)
indice_B = indice_columna(encabezados_sec, "B (mm)")
indice_H = indice_columna(encabezados_sec, "H (mm)")
indice_beta = indice_columna(encabezados_sec, "beta")
print("Columnas detectadas (indices Python):", "B =", indice_B,
      "H =", indice_H, "beta =", indice_beta)

print("\nSECCIONES")
print("Dimensiones:", secciones.shape)


#%% Cargando esfuerzos / fuerzas internas

esfuerzos = leer(Esf)

print("\nESFUERZOS")
print("Dimensiones:", esfuerzos.shape)

#%% Limpiando nodos sueltos

# Obtener todos los nodos que aparecen en conectividad
nodos_conectividad = np.concatenate((conectividad[:,2],conectividad[:,3]))

# Eliminar repetidos
nodos_conectividad = np.unique(nodos_conectividad)

# Conservar solo los nodos de coordenadas que aparecen en conectividad
coordenadas = coordenadas[np.isin(coordenadas[:,0], nodos_conectividad)]

#%% Corrigiendo valores None en numero y nombre de barra de esfuerzos

# Se supone que cada barra aparece en varias filas consecutivas.
# La primera fila del bloque tiene el numero de barra y las siguientes pueden tener None.

barra_actual = None
nombre_actual = None

for i in range(len(esfuerzos[:, 0])):
    if esfuerzos[i, 0] is not None:
        barra_actual = esfuerzos[i, 0]
    else:
        esfuerzos[i, 0] = barra_actual
    if esfuerzos[i, 1] is not None:
        nombre_actual = esfuerzos[i, 1]
    else:
        esfuerzos[i, 1] = nombre_actual


#%% Limpiando matrices

# La matriz de secciones es el modelo principal.
# Solo se conservaran barras que aparezcan simultaneamente en:
#   1. secciones
#   2. conectividad
#   3. esfuerzos

barras_secciones = secciones[:, 0]
barras_conectividad = conectividad[:, 0]
barras_esfuerzos = esfuerzos[:, 0]


# Limpiar conectividad
i = 0
while i < len(conectividad[:, 0]):
    barra = conectividad[i, 0]
    if barra not in barras_secciones or barra not in barras_esfuerzos:
        conectividad = np.delete(conectividad, i, axis=0)
    else:
        i = i + 1

# Limpiar esfuerzos
i = 0
while i < len(esfuerzos[:, 0]):
    barra = esfuerzos[i, 0]
    if barra not in barras_secciones or barra not in conectividad[:, 0]:
        esfuerzos = np.delete(esfuerzos, i, axis=0)
    else:
        i = i + 1


# Limpiar secciones para que coincidan con las barras finales
i = 0
while i < len(secciones[:, 0]):
    barra = secciones[i, 0]
    if barra not in conectividad[:, 0] or barra not in esfuerzos[:, 0]:
        secciones = np.delete(secciones, i, axis=0)
    else:
        i = i + 1


# Actualizar cantidades despues de limpiar
nbarras_con = len(conectividad[:, 0])
nbarras_sec = len(secciones[:, 0])
nbarras_esf = len(esfuerzos[:, 0])

print("\nDESPUES DE LIMPIAR")
print("Barras en conectividad:", nbarras_con)
print("Barras en secciones:", nbarras_sec)
print("Filas en esfuerzos:", nbarras_esf)
print("Barras diferentes en esfuerzos:", len(np.unique(esfuerzos[:, 0])))


#%% Seccion de barras

# 12 columnas:
# 0-6  -> datos de conectividad
# 7-8  -> dimensiones de seccion
# 9-10 -> axil en nodo i y nodo j
# 11+   -> disponible para calculos posteriores

Datos = np.empty((nbarras_con, 26), dtype=object)

# Inicializar todo en None de forma explicita
Datos[:, :] = None

# Copiar conectividad
for j in range(7):
    Datos[:, j] = conectividad[:, j]

# Agregar dimensiones de seccion
for i in range(nbarras_con):
    barra = Datos[i, 0]
    for j in range(nbarras_sec):
        if barra == secciones[j, 0]:
            Datos[i, 7] = secciones[j, indice_B] / 10
            Datos[i, 8] = secciones[j, indice_H] / 10
            Datos[i, 9] = secciones[j, indice_beta]
            break

#%% Axil de cada nodo

nodo_i = []
nodo_j = []
Axil_nodoi = []
Axil_nodoj = []
My_nodoi = []
My_nodoj = []
Mz_nodoi = []
Mz_nodoj = []

for i in range(nbarras_con):
    barra = Datos[i, 0]
    nodoi = Datos[i, 2]
    nodoj = Datos[i, 3]

    nodo_i.append(nodoi)
    nodo_j.append(nodoj)

    # Buscar todas las filas que pertenecen a esta barra en esfuerzos
    filas_barra = []

    for j in range(nbarras_esf):
        if esfuerzos[j, 0] == barra:
            filas_barra.append(j)

    # Cada barra debe tener 6 filas de resultados segun TRICALC al tener subdivision de barras en 3 partes
    if len(filas_barra) >= 6:

        # Para axiles
        # En el archivo de esfuerzos:
        # posicion local 3 -> axil del nodo i
        # posicion local 5 -> axil del nodo j
        fila_i = filas_barra[3]
        fila_j = filas_barra[5]
        Datos[i, 10] = esfuerzos[fila_i, 10]
        Datos[i, 11] = esfuerzos[fila_j, 10]
        Axil_nodoi.append(esfuerzos[fila_i, 10])
        Axil_nodoj.append(esfuerzos[fila_j, 10])
        
        # Para My
        fila_i = filas_barra[0]
        fila_j = filas_barra[3]
        if abs(esfuerzos[fila_i, 8])>abs(esfuerzos[fila_j, 8]):
            My=esfuerzos[fila_i, 8]
        if abs(esfuerzos[fila_i, 8])<abs(esfuerzos[fila_j, 8]):
            My=esfuerzos[fila_j, 8]
        My_nodoi.append(My)
        Datos[i, 12] = My
        
        fila_i = filas_barra[2]
        fila_j = filas_barra[5]
        if abs(esfuerzos[fila_i, 8])>abs(esfuerzos[fila_j, 8]):
            My=esfuerzos[fila_i, 8]
        if abs(esfuerzos[fila_i, 8])<abs(esfuerzos[fila_j, 8]):
            My=esfuerzos[fila_j, 8]
        My_nodoj.append(My)
        Datos[i, 13] = My
        
        # Para Mz
        fila_i = filas_barra[0]
        fila_j = filas_barra[3]
        if abs(esfuerzos[fila_i, 9])>abs(esfuerzos[fila_j, 9]):
            Mz=esfuerzos[fila_i, 9]
        if abs(esfuerzos[fila_i, 9])<abs(esfuerzos[fila_j, 9]):
            Mz=esfuerzos[fila_j, 9]
        Mz_nodoi.append(Mz)
        Datos[i, 14] = Mz
        
        fila_i = filas_barra[2]
        fila_j = filas_barra[5]
        if abs(esfuerzos[fila_i, 9])>abs(esfuerzos[fila_j, 9]):
            Mz=esfuerzos[fila_i, 9]
        if abs(esfuerzos[fila_i, 9])<abs(esfuerzos[fila_j, 9]):
            Mz=esfuerzos[fila_j, 9]
        Mz_nodoj.append(Mz)
        Datos[i, 15] = Mz

    else:
        print("BARRA CON MENOS DE 6 FILAS DE ESFUERZOS ->","fila Datos =", i,"barra =", barra,"filas encontradas =", len(filas_barra))


#%% Verificacion de axiles faltantes

problemas = 0

for i in range(nbarras_con):
    if Datos[i, 9] is None or Datos[i, 10] is None:
        problemas = problemas + 1
        print(
            "AXIL NO ENCONTRADO ->",
            "fila Datos =", i,
            "barra =", Datos[i, 0],
            "nodo i =", Datos[i, 2],
            "nodo j =", Datos[i, 3],
            "axil i =", Datos[i, 9],
            "axil j =", Datos[i, 10])

if problemas == 0:
    print("\nTodos los axiles fueron encontrados correctamente.")
else:
    print("\nCantidad de barras con axiles faltantes:", problemas)


#%% Listas finales de axiles

# Se extraen directamente desde Datos para garantizar que tengan
# exactamente la misma cantidad de filas que la matriz Datos.

Axil_nodoi = Datos[:, 10]
Axil_nodoj = Datos[:, 11]


#%% Calculando axil por nodo
# node=[]
# axil=[]
# mom_y=[]
# mom_z=[]

# print("\nCalculando axiles y momentos por nodo.")
# n_nodos=len(coordenadas[:,0])
# for i in range(n_nodos):
#     print("\nNodo "+str(i)+" \nde "+str(n_nodos))
#     ax=0                                                                       #acumulador de axiles en caso de que un nodo lo compartan mas de una barra
#     my=0
#     mz=0
#     s1=0 
#     s2=0
#     s3=0
#     for j in range(len(Datos[:,0])):
#         for k in range(len(Datos[:,0])):
#             if coordenadas[i,0]==Datos[j,2] and coordenadas[i,0]==Datos[k,3]:  # Encuentra el mismo nodo en inicial y final    
#                 ax=ax+(Datos[k,11]-Datos[j,10])
#                 my=my+(Datos[k,13]-Datos[j,12])
#                 mz=mz+(Datos[k,15]-Datos[j,14])
#                 s1=1
#                 break
#     if s1==0:
#         for j in range(len(Datos[:,0])):
#             if coordenadas[i,0]==Datos[j,2]:                                   # Encuenta el nodo solo en inicial
#                 s2=1
#                 ax=Datos[j,10]
#                 my=Datos[j,12]
#                 mz=Datos[j,14]
#                 break
    
#         for k in range(len(Datos[:,0])):
#             if coordenadas[i,0]==Datos[k,3]:                                   # Encuenta el nodo solo en final
#                 s3=1
#                 ax=Datos[k,11]
#                 my=Datos[k,13]
#                 mz=Datos[k,15]
#                 break
    
#     if s1==1:
#         node.append(coordenadas[i,0])
#         axil.append(ax)
#         mom_y.append(my)
#         mom_z.append(mz)
    
#     if s2==1:
#         node.append(coordenadas[i,0])
#         axil.append(ax)
#         mom_y.append(my)
#         mom_z.append(mz)
    
#     if s3==1:
#         node.append(coordenadas[i,0])
#         axil.append(ax)
#         mom_y.append(my)
#         mom_z.append(mz)

# # Uniendo ambos vectores
# # Axil_nodos = np.column_stack((node, axil))
# FI_nodos=np.column_stack((node, axil,mom_y,mom_z))

# ChatGPT version (muy rapida)
node = []
axil = []
mom_y = []
mom_z = []

print("\nCalculando axiles y momentos por nodo.")

# Diccionario:
# nodo inicial -> fila de Datos
barra_nodo_i = {}

# nodo final -> fila de Datos
barra_nodo_j = {}

for i in range(len(Datos[:,0])):
    barra_nodo_i[Datos[i,2]] = i
    barra_nodo_j[Datos[i,3]] = i

n_nodos = len(coordenadas[:,0])

for i in range(n_nodos):
    nodo = coordenadas[i,0]
    # Buscar directamente, sin recorrer todas las barras
    j = barra_nodo_i.get(nodo)
    k = barra_nodo_j.get(nodo)

    # Nodo intermedio:
    # final de barra inferior + inicial de barra superior
    if j is not None and k is not None:
        ax = Datos[k,11] - Datos[j,10]
        my = Datos[k,13] - Datos[j,12]
        mz = Datos[k,15] - Datos[j,14]

    # Nodo inferior:
    # solamente inicial
    elif j is not None:
        ax = Datos[j,10]
        my = Datos[j,12]
        mz = Datos[j,14]

    # Nodo superior:
    # solamente final
    elif k is not None:
        ax = Datos[k,11]
        my = Datos[k,13]
        mz = Datos[k,15]

    else:
        continue
    node.append(nodo)
    axil.append(ax)
    mom_y.append(my)
    mom_z.append(mz)


FI_nodos = np.column_stack((node,axil,mom_y,mom_z))

#%% Ordenamiento de nodos, cotas, axiles, momentos

nodos = []
cotas = []
axiles = []
moment_y= []
moment_z= []

for i in range(len(FI_nodos[:,0])):
    nodo = FI_nodos[i,0]
    axil_nodo = FI_nodos[i,1]
    my_nodo = FI_nodos[i,2]
    mz_nodo = FI_nodos[i,3]
    for j in range(len(coordenadas[:,0])):
        if nodo == coordenadas[j,0]:
            nodos.append(nodo)
            cotas.append(coordenadas[j,2])
            axiles.append(axil_nodo)
            moment_y.append(my_nodo)
            moment_z.append(mz_nodo)
            break

# Matriz completa
# columna 0 = nodo
# columna 1 = cota
# columna 2 = axil
Nodos_cotas_axil = np.column_stack((nodos,cotas,axiles,moment_y,moment_z))

# Ordenar de menor a mayor cota
orden = np.argsort(Nodos_cotas_axil[:,1].astype(float))
Nodos_cotas_axil = Nodos_cotas_axil[orden]

# Extraer nuevamente las matrices si las queremos separadas
# Nodos_cotas = Nodos_cotas_axil[:,0:2]
# Axil_nodos = Nodos_cotas_axil[:,[0,2]]

#%% Dimension minima de pilar SOLO POR AXIL
print("\nPredimensionando pilares.")
f=10**6/9.81/100**2/yc # Conversion a kg/cm2 
for i in range(len(Datos[:,0])):
    k=16
    print("\nPilar "+str(i)+" \nde "+str(len(Datos[:,0])))
    for j in range(len(HA)):
        Ax_max=max(abs(Datos[i,10]),abs(Datos[i,11]))
        if (Datos[i,10])<0:
            Ax_max=-Ax_max
        if (Datos[i,11])<0:
            Ax_max=-Ax_max
            
        Ar_colocada=Datos[i,7]*Datos[i,8]
        Ar_requerida=round(abs(Ax_max*1000/(HA[j]*f)),2)
        Datos[i,k]=Ar_requerida
        Datos[i,k+1]=Ar_colocada
        if Ar_requerida >= Ar_colocada:
            if Datos[i,7]>Datos[i,8]:
                b=Datos[i,8]
                h=int(np.ceil((Ar_requerida/b) / mult) *mult)
                Datos[i,k+2]="Aumentar a "+str(h)+"x"+str(b)+" cm"
            if Datos[i,7]<Datos[i,8]:
                b=Datos[i,7]
                h=int(np.ceil((Ar_requerida/b) / mult) *mult)
                Datos[i,k+2]="Aumentar a "+str(b)+"x"+str(h)+" cm"
            if Datos[i,7]==Datos[i,8]:
                b=Datos[i,7]
                h=int(np.ceil((Ar_requerida)**0.5 / mult) *mult)
                Datos[i,k+2]="Aumentar a "+str(h)+"x"+str(h)+" cm"
        else:
            if Ar_requerida>0:
                if Ar_colocada/Ar_requerida>0.95:
                    Datos[i,k+2]="Bien"                                              #Verificar dimensiones del pilar
                if Ar_colocada/Ar_requerida<=0.95:
                    Datos[i,k+2]="Bien. Es posible reducir sección"

#%% Ordenando matriz Datos por cota del nodo final
k=k+3
print("\nOrdenando nodos por cota.")
cotas_barras = []
for i in range(len(Datos[:,0])):
    nodo_final = Datos[i,3]
    for j in range(len(coordenadas[:,0])):
        if nodo_final == coordenadas[j,0]:
            cota = coordenadas[j,2]
            cotas_barras.append(cota)
            break

# Convertir a vector NumPy
cotas_barras = np.array(cotas_barras, dtype=float)

# Ordenar de menor a mayor cota
orden_Datos = np.argsort(cotas_barras)

Datos = Datos[orden_Datos]
cotas_barras = cotas_barras[orden_Datos]

# Guardar cota del nodo final en la ultima columna de Datos
Datos[:,k] = cotas_barras

#%% Agregando axil resultante del nodo final a Datos

# Buscar el axil correspondiente al nodo final de cada barra
for i in range(len(Datos[:,0])):
    nodo_final = Datos[i,3]
    for j in range(len(FI_nodos[:,0])):
        if nodo_final == FI_nodos[j,0]:
            Datos[i,k+1] = round(float(FI_nodos[j,1]),2)                       # Axiles
            Datos[i,k+2] = round(float(FI_nodos[j,2]),2)                       # Mz
            Datos[i,k+3] = round(float(FI_nodos[j,3]),2)                       # My
            break

#%% Espesor de losa requerido y As min
k=k+4
f=10**6/9.81/100**2                                                            # Conversion a kg/cm2

for j in range(len(HA)):
    for i in range(len(Datos[:,0])):
        Mymax=max(abs(Datos[i,12]),abs(Datos[i,13]))
        Mzmax=max(abs(Datos[i,14]),abs(Datos[i,15]))
        dreq=(max(Mymax,Mzmax)*1000*100/(0.85*HA[j]*f*100*0.19))**0.5          # 100 es para 1 m de ancho, 1000*100 transformacion de T.m a kg.cm
        Datos[i,k]=math.ceil(dreq+r)
        # As min Y
        Datos[i,k+1]=round((dreq-(dreq**2-2*Mymax*100000/(0.85*0.9*HA[j]*f*100))**0.5)/(Fy*f/(0.85*HA[j]*f*100)),2)
        # As min Z
        Datos[i,k+2]=round((dreq-(dreq**2-2*Mzmax*100000/(0.85*0.9*HA[j]*f*100))**0.5)/(Fy*f/(0.85*HA[j]*f*100)),2)


#%% Nodos de cimentacion: esfuerzos completos del extremo inferior
# Se trabaja antes de eliminar la columna 6 de Datos.
# Identificar el extremo inferior por su cota, sin asumir el sentido i-j.
cotas_nodos = {fila[0]: float(fila[2]) for fila in coordenadas}
tramos_cimentacion = []
nodos_con_pilar_debajo = set()

for fila in Datos:
    ni, nj = fila[2], fila[3]
    zi, zj = cotas_nodos.get(ni), cotas_nodos.get(nj)
    if zi is None or zj is None or abs(zi - zj) <= 1e-6:
        continue
    if zi < zj:
        tramos_cimentacion.append((fila, ni, zi, True))
        nodos_con_pilar_debajo.add(nj)
    else:
        tramos_cimentacion.append((fila, nj, zj, False))
        nodos_con_pilar_debajo.add(ni)

# Agrupar las filas originales de esfuerzos por barra.
filas_esfuerzos_cimentacion = {}
for fila in esfuerzos:
    filas_esfuerzos_cimentacion.setdefault(fila[0], []).append(fila)

registros_cimentacion = []
for fila, nodo, cota, extremo_i in tramos_cimentacion:
    if nodo in nodos_con_pilar_debajo:
        continue
    # Mismo criterio de envolventes que el codigo original, sin restas.
    # Leer directamente para evitar arrastrar momentos en caso de empate.
    resultados = filas_esfuerzos_cimentacion.get(fila[0], [])
    ax_cim = my_cim = mz_cim = None
    if len(resultados) >= 6:
        a, b = (0, 3) if extremo_i else (2, 5)
        ax_cim = resultados[b][10]
        for columna in (8, 9):
            valores = [resultados[a][columna], resultados[b][columna]]
            momento = max(valores, key=abs) if all(v is not None for v in valores) else None
            if columna == 8:
                my_cim = momento
            else:
                mz_cim = momento
    registros_cimentacion.append([nodo, fila[0], fila[1], cota,
                                  fila[7], fila[8], fila[9],
                                  ax_cim, my_cim, mz_cim])

registros_cimentacion.sort(key=lambda fila: (fila[3], str(fila[2]), str(fila[1])))
Datos_Cimentacion = np.array(registros_cimentacion, dtype=object).reshape(-1, 10)
titulos_cimentacion = ["Nodo", "Barra", "Nombre", "Cota (cm)",
                       "B (cm)", "H (cm)", "Rotación (º)",
                       "Axil (T)", "My (T.m)", "Mz (T.m)"]
Datos_Cimentacion_excel = pd.DataFrame(Datos_Cimentacion, columns=titulos_cimentacion)
print("Nodos de cimentacion (registros por barra):", len(Datos_Cimentacion))


#%% Guardando en Excel
# Borrando columna 6
Datos=np.delete(Datos, 6, axis=1)
print("\nGenerando archivo en Excel.")
titulos = ["Barra",
    "Nombre",
    "Nodo inicial",
    "Nodo final",
    "Longitud (cm)",
    "Crecimiento",
    "B (cm)",
    "H (cm)",
    "Rotación (º)",
    "Axil nodo inicial",
    "Axil nodo final",
    "My nodo inicial",
    "My nodo final",
    "Mz nodo inicial",
    "Mz nodo final",
    "Area mínima por compresion cm2",
    "Area colocada cm2",
    "Estado",
    "Cota nodo final (cm)",
    "Corte por punzonamiento (T)",
    "My resultante (T.m)",
    "Mz resultante (T.m)",
    "dmin (cm)",
    "AsY req (cm2)",
    "AsZ req (cm2)"]


# Convertir Datos a DataFrame
Datos_excel = pd.DataFrame(Datos,columns=titulos)

#%% Consistencia de secciones entre plantas de un mismo pilar
# Regla: al bajar de cota, B y H no deben disminuir.
# Se comparan los tramos consecutivos de un mismo nombre de pilar.
# La advertencia se escribe en el tramo INFERIOR que incumple.
Datos_excel["Consistencia"] = ""

for nombre, grupo in Datos_excel.groupby("Nombre", sort=False):
    if pd.isna(nombre) or str(nombre).strip() == "":
        continue

    grupo = grupo.copy()
    for columna in ["Cota nodo final (cm)", "B (cm)", "H (cm)"]:
        grupo[columna] = pd.to_numeric(grupo[columna], errors="coerce")

    # No se comparan filas con datos incompletos.
    grupo = grupo.dropna(subset=["Cota nodo final (cm)", "B (cm)", "H (cm)"])
    grupo = grupo.sort_values("Cota nodo final (cm)", ascending=False)

    # Comparar solo cotas diferentes, de arriba hacia abajo.
    filas = list(grupo.iterrows())
    for j in range(1, len(filas)):
        indice_superior, superior = filas[j - 1]
        indice_inferior, inferior = filas[j]
        if inferior["Cota nodo final (cm)"] == superior["Cota nodo final (cm)"]:
            continue

        b_sup, h_sup = superior["B (cm)"], superior["H (cm)"]
        b_inf, h_inf = inferior["B (cm)"], inferior["H (cm)"]
        if b_inf < b_sup - 1e-6 or h_inf < h_sup - 1e-6:
            aviso = (f"ADVERTENCIA: en cota {inferior['Cota nodo final (cm)']:g} cm "
                     f"({b_inf:g}x{h_inf:g}) es menor en B o H que en "
                     f"cota {superior['Cota nodo final (cm)']:g} cm "
                     f"({b_sup:g}x{h_sup:g})")
            Datos_excel.at[indice_inferior, "Consistencia"] = aviso

print("Inconsistencias de seccion:", (Datos_excel["Consistencia"] != "").sum())

# Guardar archivo Excel
with pd.ExcelWriter("Resultados_Punzonado.xlsx", engine="openpyxl") as writer:
    Datos_excel.to_excel(writer, sheet_name="Sheet1", index=False)
    Datos_Cimentacion_excel.to_excel(writer, sheet_name="Nodos de cimentacion", index=False)

print("\nArchivo Resultados_Punzonado.xlsx creado correctamente.")

#%% Formato Excel: resaltar solamente advertencias
from openpyxl import load_workbook
from openpyxl.styles import PatternFill

archivo_excel = "Resultados_Punzonado.xlsx"
wb = load_workbook(archivo_excel)
ws = wb.active
encabezados = {celda.value: celda.column for celda in ws[1]}
col_estado = encabezados["Estado"]
col_consistencia = encabezados["Consistencia"]
rojo = PatternFill(fill_type="solid", fgColor="FFFFC7CE")

for fila in range(2, ws.max_row + 1):
    celda_estado = ws.cell(row=fila, column=col_estado)
    celda_consistencia = ws.cell(row=fila, column=col_consistencia)
    if str(celda_estado.value or "").strip().startswith("Aumentar"):
        celda_estado.fill = rojo
    if str(celda_consistencia.value or "").strip():
        celda_consistencia.fill = rojo

ws.column_dimensions[ws.cell(row=1, column=col_consistencia).column_letter].width = 85
wb.save(archivo_excel)


#%% Exportacion AutoCAD: plantas 2D con secciones rotadas
import math
import ezdxf
from ezdxf import bbox
from ezdxf.enums import TextEntityAlignment
from pathlib import Path

# En la matriz Datos ya exportada a Excel:
# nombre=1, nodo inicial=2, nodo final=3,
# B(cm)=6, H(cm)=7, beta(grados)=8, cota final=18, cortante por punzonamiento=19.
# Coordenadas: columna 0=nodo, 1=X, 2=Z(cota), 3=Y.
INDICE_X = 1
INDICE_Z = 2
INDICE_Y = 3
ALTURA_TEXTO = 12.0  # cm en espacio modelo; ajustar a escala de plano
DISTANCIA_ETIQUETA = 12.0
SEPARACION_PLANTAS = 1000  # cm libres entre plantas
ALTURA_TITULO = 65.0
MARGEN_TITULO = 100.0
SIGNO_BETA = -1.0  # Reflexion del eje horizontal Y al exportar a CAD
ARCHIVO_SALIDA = Path.cwd() / 'Pilares_2D_3D.dxf'


def numero(valor):
    try:
        n = float(valor)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def etiqueta_num(valor, dec=2):
    n = numero(valor)
    return f'{n:.{dec}f}' if n is not None else 'S/D'


# Crear archivo nuevo; no modifica ningun DWG/DXF existente
cad = ezdxf.new('R2013', setup=True)
cad.header['$INSUNITS'] = 5  # 5 = centimetros
msp = cad.modelspace()

# Mapa de coordenadas por identificador de nodo
nodos_xyz = {}

for registro in coordenadas:
    if len(registro) <= max(INDICE_X, INDICE_Y, INDICE_Z):
        continue

    x = numero(registro[INDICE_X])
    y = numero(registro[INDICE_Y])
    z = numero(registro[INDICE_Z])

    if None not in (x, y, z):
        nodos_xyz[str(registro[0]).strip()] = (x, -y, z)

plantas = set()
entidades_plantas = {}
correctos = 0
omitidos = []

for fila in Datos:
    nombre = str(fila[1]).strip() if fila[1] is not None else ''
    if not nombre or nombre.lower() in ('none', 'nan'):
        continue

    pi = nodos_xyz.get(str(fila[2]).strip())
    pj = nodos_xyz.get(str(fila[3]).strip())
    b = numero(fila[6])
    h = numero(fila[7])
    beta = numero(fila[8])
    if beta is None:
        print(f"AVISO: {nombre}, beta no disponible; se dibuja a 0 grados")
        beta = 0.0
    # Tras eliminar la columna 6 de Datos, el cortante por punzonamiento queda en la columna 19.
    cortante = numero(fila[19])
    if pi is None or pj is None or b is None or h is None or b <= 0 or h <= 0:
        omitidos.append((nombre, 'Faltan nodos o seccion B/H'))
        continue

    # Planta identificada por la cota REAL del nodo final (en cm)
    cota = pj[2]
    cota_id = f'{cota:.2f}'.replace('-', 'M').replace('.', '_')
    capa_2d = f'P_{cota_id}_PILARES'
    capa_datos = f'P_{cota_id}_DATOS'
    if capa_2d not in cad.layers:
        cad.layers.new(capa_2d, dxfattribs={'color': 7})
        cad.layers.new(capa_datos, dxfattribs={'color': 3})
    plantas.add(cota)
    entidades = entidades_plantas.setdefault(cota, [])

    # PLANTA 2D: rectangulo centrado en nodo final, en z=0.
    # Se dibuja inicialmente en coordenadas reales y luego se desplaza por planta.
    x, y, _ = pj
    angulo = math.radians(SIGNO_BETA * beta)
    coseno = math.cos(angulo)
    seno = math.sin(angulo)
    esquinas = [(-b/2, -h/2), (b/2, -h/2),
                (b/2, h/2), (-b/2, h/2)]
    puntos2d = [(x + u*coseno - v*seno, y + u*seno + v*coseno)
                for u, v in esquinas]
    entidades.append(msp.add_lwpolyline(puntos2d, close=True, dxfattribs={'layer': capa_2d}))

    # Texto DXF: solo nombre del pilar, seccion y cortante por punzonamiento.
    lineas = [nombre, f'{b:g} x {h:g} cm',
              f'Vpunz = {etiqueta_num(cortante)} T']
    tx = max(p[0] for p in puntos2d) + DISTANCIA_ETIQUETA
    ty = max(p[1] for p in puntos2d)
    for j, contenido in enumerate(lineas):
        entidades.append(msp.add_text(contenido, dxfattribs={
            'layer': capa_datos, 'height': ALTURA_TEXTO,
            'insert': (tx, ty - j*ALTURA_TEXTO*1.5, 0)
        }))

    correctos += 1

#%% Distribuir plantas 2D de abajo hacia arriba
# Se incluye el texto en el bounding box de cada planta.
if entidades_plantas:
    cajas = {cota: bbox.extents(entidades) for cota, entidades in entidades_plantas.items()}
    x_origen = min(caja.extmin.x for caja in cajas.values())
    y_siguiente = min(caja.extmin.y for caja in cajas.values())

    for cota in sorted(entidades_plantas):
        entidades = entidades_plantas[cota]
        caja = cajas[cota]
        dx = x_origen - caja.extmin.x
        dy = y_siguiente - caja.extmin.y
        for entidad in entidades:
            entidad.translate(dx, dy, 0)

        cota_id = f'{cota:.2f}'.replace('-', 'M').replace('.', '_')
        titulo = msp.add_text(f'PLANTA - COTA {cota:g} cm', dxfattribs={
            'layer': f'P_{cota_id}_DATOS', 'height': ALTURA_TITULO,
            'insert': (x_origen, caja.extmax.y + dy + MARGEN_TITULO, 0)
        })
        entidades.append(titulo)
        caja_final = bbox.extents(entidades)
        y_siguiente = caja_final.extmax.y + SEPARACION_PLANTAS

cad.saveas(ARCHIVO_SALIDA)
print('\nDXF generado:', ARCHIVO_SALIDA)
print('Pilares dibujados:', correctos)
print('Plantas:', len(plantas), sorted(plantas))
print('Pilares omitidos:', len(omitidos))
for nombre, motivo in omitidos[:20]:
    print(' -', nombre, ':', motivo)





#%% Exportacion AutoCAD: plantas 2D con esfuerzos maximos
import math
import ezdxf
from ezdxf import bbox
from ezdxf.enums import TextEntityAlignment
from pathlib import Path

# En la matriz Datos ya exportada a Excel:
# nombre=1, nodo inicial=2, nodo final=3,
# B(cm)=6, H(cm)=7, beta(grados)=8, cota final=18, cortante por punzonamiento=19.
# Axil i/j=9/10, My i/j=11/12, Mz i/j=13/14.
# Coordenadas: columna 0=nodo, 1=X, 2=Z(cota), 3=Y.
INDICE_X = 1
INDICE_Z = 2
INDICE_Y = 3
ALTURA_TEXTO = 12.0  # cm en espacio modelo; ajustar a escala de plano
DISTANCIA_ETIQUETA = 12.0
SEPARACION_PLANTAS = 800.0  # cm libres entre plantas
ALTURA_TITULO = 65.0
MARGEN_TITULO = 100.0
SIGNO_BETA = -1.0  # Reflexion del eje horizontal Y al exportar a CAD
ARCHIVO_SALIDA = Path.cwd() / 'Pilares_Esfuerzos.dxf'


def numero(valor):
    try:
        n = float(valor)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def etiqueta_num(valor, dec=2):
    n = numero(valor)
    return f'{n:.{dec}f}' if n is not None else 'S/D'


def esfuerzo_maximo(valor_i, valor_j):
    # No ocultar la falta de resultados en uno de los extremos.
    a = numero(valor_i)
    b = numero(valor_j)
    if a is None or b is None:
        return None
    return max((a, b), key=abs)


# Crear archivo nuevo; no modifica ningun DWG/DXF existente
cad = ezdxf.new('R2013', setup=True)
cad.header['$INSUNITS'] = 5  # 5 = centimetros
msp = cad.modelspace()

# Mapa de coordenadas por identificador de nodo
nodos_xyz = {}

for registro in coordenadas:
    if len(registro) <= max(INDICE_X, INDICE_Y, INDICE_Z):
        continue

    x = numero(registro[INDICE_X])
    y = numero(registro[INDICE_Y])
    z = numero(registro[INDICE_Z])

    if None not in (x, y, z):
        nodos_xyz[str(registro[0]).strip()] = (x, -y, z)

plantas = set()
entidades_plantas = {}
correctos = 0
omitidos = []

for fila in Datos:
    nombre = str(fila[1]).strip() if fila[1] is not None else ''
    if not nombre or nombre.lower() in ('none', 'nan'):
        continue

    pi = nodos_xyz.get(str(fila[2]).strip())
    pj = nodos_xyz.get(str(fila[3]).strip())
    b = numero(fila[6])
    h = numero(fila[7])
    beta = numero(fila[8])
    if beta is None:
        print(f"AVISO: {nombre}, beta no disponible; se dibuja a 0 grados")
        beta = 0.0
    axil_max = esfuerzo_maximo(fila[9], fila[10])
    My_max = esfuerzo_maximo(fila[11], fila[12])
    Mz_max = esfuerzo_maximo(fila[13], fila[14])
    if pi is None or pj is None or b is None or h is None or b <= 0 or h <= 0:
        omitidos.append((nombre, 'Faltan nodos o seccion B/H'))
        continue

    # Planta identificada por la cota REAL del nodo final (en cm)
    cota = pj[2]
    cota_id = f'{cota:.2f}'.replace('-', 'M').replace('.', '_')
    capa_2d = f'P_{cota_id}_PILARES'
    capa_datos = f'P_{cota_id}_DATOS'
    if capa_2d not in cad.layers:
        cad.layers.new(capa_2d, dxfattribs={'color': 7})
        cad.layers.new(capa_datos, dxfattribs={'color': 3})
    plantas.add(cota)
    entidades = entidades_plantas.setdefault(cota, [])

    # PLANTA 2D: rectangulo centrado en nodo final, en z=0.
    # Se dibuja inicialmente en coordenadas reales y luego se desplaza por planta.
    x, y, _ = pj
    angulo = math.radians(SIGNO_BETA * beta)
    coseno = math.cos(angulo)
    seno = math.sin(angulo)
    esquinas = [(-b/2, -h/2), (b/2, -h/2),
                (b/2, h/2), (-b/2, h/2)]
    puntos2d = [(x + u*coseno - v*seno, y + u*seno + v*coseno)
                for u, v in esquinas]
    entidades.append(msp.add_lwpolyline(puntos2d, close=True, dxfattribs={'layer': capa_2d}))

    # Texto DXF: nombre, seccion y esfuerzos maximos de barra.
    lineas = [nombre, f'{b:g} x {h:g} cm',
              f'N = {etiqueta_num(axil_max)} T',
              f'My = {etiqueta_num(My_max)} T.m',
              f'Mz = {etiqueta_num(Mz_max)} T.m']
    tx = max(p[0] for p in puntos2d) + DISTANCIA_ETIQUETA
    ty = max(p[1] for p in puntos2d)
    for j, contenido in enumerate(lineas):
        entidades.append(msp.add_text(contenido, dxfattribs={
            'layer': capa_datos, 'height': ALTURA_TEXTO,
            'insert': (tx, ty - j*ALTURA_TEXTO*1.5, 0)
        }))

    correctos += 1

#%% Distribuir plantas 2D de abajo hacia arriba
# Se incluye el texto en el bounding box de cada planta.
if entidades_plantas:
    cajas = {cota: bbox.extents(entidades) for cota, entidades in entidades_plantas.items()}
    x_origen = min(caja.extmin.x for caja in cajas.values())
    y_siguiente = min(caja.extmin.y for caja in cajas.values())

    for cota in sorted(entidades_plantas):
        entidades = entidades_plantas[cota]
        caja = cajas[cota]
        dx = x_origen - caja.extmin.x
        dy = y_siguiente - caja.extmin.y
        for entidad in entidades:
            entidad.translate(dx, dy, 0)

        cota_id = f'{cota:.2f}'.replace('-', 'M').replace('.', '_')
        titulo = msp.add_text(f'PLANTA - COTA {cota:g} cm', dxfattribs={
            'layer': f'P_{cota_id}_DATOS', 'height': ALTURA_TITULO,
            'insert': (x_origen, caja.extmax.y + dy + MARGEN_TITULO, 0)
        })
        entidades.append(titulo)
        caja_final = bbox.extents(entidades)
        y_siguiente = caja_final.extmax.y + SEPARACION_PLANTAS

cad.saveas(ARCHIVO_SALIDA)
print('\nDXF generado:', ARCHIVO_SALIDA)
print('Pilares dibujados:', correctos)
print('Plantas:', len(plantas), sorted(plantas))
print('Pilares omitidos:', len(omitidos))
for nombre, motivo in omitidos[:20]:
    print(' -', nombre, ':', motivo)



