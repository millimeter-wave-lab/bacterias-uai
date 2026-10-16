# Simulación FTIR de UC/UAI — dos diseños instrumentales

## Archivos

- `Simulacion_FTIR_UC_UAI_Filtros_Red.ipynb`: notebook **independiente** (incluye todo el código).
- `simular_instrumentos_ftir.py`: módulo opcional para importar las mismas funciones desde otros notebooks o scripts.
- `canales_rueda_filtros.csv`: centros, anchos de banda (FWHM) y conversiones espectrales.
- `canales_red_difraccion.csv`: 51 posiciones / anchura instrumental correspondiente.
- `respuestas_instrumentales.png`: curvas gaussianas **teóricas**, no resultados experimentales.

## Para ejecutar

1. Instala `numpy pandas scipy matplotlib scikit-learn jupyterlab` (o ejecuta el notebook en tu ambiente Python con estas dependencias).
2. Coloca tus archivos FTIR de las dos instituciones en una subcarpeta `datos/` del notebook, o ajusta el diccionario `SOURCES` en su sección 4.
3. Los CSV aceptados pueden ser espectros en formato ancho (`name`, columnas de números de onda), largo (`name`, `wavenumber`, `absorbance`) o traspuesto (`wavenumber`, columnas de espectros). Los encabezados de números de onda van en **cm⁻¹**. Se requiere, al menos, cobertura 800–1300 cm⁻¹ por institución.
4. Une tus metadatos a partir de `name` y selecciona `LABEL_COL` de acuerdo con la variable biológica que quieres separar; por ejemplo `species`, `target group`, serotipo, etc. `isolate` debe identificar a los aislados cuando existan réplicas.
5. Configura `SIGNAL_TYPE`: `absorbance`, `transmittance` (0–1) o `percent_T` (0–100). **No** ingreses espectros preprocesados en derivada o SNV: preprocesa después de la simulación.
6. Ejecuta las celdas. Si faltan los CSV, el notebook muestra las bandas y prueba las conversiones, pero omite los resultados de muestras reales.

## Salidas

La carpeta `resultados_ftirsimulacion/` tendrá tablas separadas por `sample_id`:

- `metadata_muestras.csv`
- `espectros_ftir_original.csv` (referencia 800–1300 cm⁻¹ cada 2 cm⁻¹)
- `espectros_rueda_filtros.csv` (10 bandas predeterminadas, 12 si activas las opcionales)
- `espectros_red_difraccion.csv` (51 posiciones)
- `canales_*.csv`: diseños y cobertura óptica teórica
- `clusters_PCA_*.csv` y `comparacion_clusters.csv`: PCA, silhouette y ARI
- `comparacion_clusters_por_sitio.csv`: métricas separadas de UC/UAI
- `validacion_por_aislado.csv`: balanced accuracy con réplicas del aislado separadas entre folds
- `validacion_entre_sitios.csv`: entrenamiento UC → prueba UAI y viceversa

## Modelado físico

- **Rueda**: bandas gaussianas en longitud de onda, FWHM especificado en nm. La banda 12,40 µm lleva FWHM **250 nm**.
- **Red**: 51 centros 1300, 1290, …, 800 cm⁻¹. Por defecto se usa un FWHM **constante de 0,108 µm**, equivalente a **10,8 cm⁻¹** a 1000 cm⁻¹. La resolución en cm⁻¹ varía en el rango (aprox. 18,25 a 1300 cm⁻¹ y 6,91 a 800 cm⁻¹). Alternativamente puede usarse FWHM constante en cm⁻¹.
- La simulación integra **transmitancia** con pesos gaussianos en longitud de onda. Se aproxima I0(λ) constante para cada ventana. La salida es absorbancia efectiva en cada canal. Se diagnostica truncamiento de respuesta en los límites del rango FTIR y se avisa si la cobertura es <95 %.
- **No** se consideran automáticamente la función espectral real de filtros/slit, detector MIR, fuente, ruido, deriva o desplazamiento del centro espectral. Son datos que deben calibrarse para inferir desempeño real.
- Las métricas obtenidas con datos reales son descriptivas; la selección del prototipo requiere validación por aislado, entre sitios y mediciones repetidas.

**No se incluyen espectros UC/UAI ni resultados de clusters reales**, porque no se proporcionaron sus CSV en esta conversación.
