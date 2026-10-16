"""Simulación espectral de rueda de filtros y monocromador de red de difracción.

Autores: notebook FTIR Salmonella (plantilla reproducible).
Unidades: número de onda en cm^-1, longitud de onda y FWHM en micrómetros.
Las medidas ópticas se promedian como TRANSMITANCIA y luego se convierten a absorbancia.
Esta aproximación asume iluminante/óptica/detector planos en cada banda (I0 constante).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import warnings

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.special import ndtr
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, balanced_accuracy_score, silhouette_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.base import BaseEstimator, TransformerMixin


FILTERS = [
    (8.00, 500), (8.50, 500), (9.00, 500), (9.50, 500),
    (10.00, 300), (10.50, 300), (11.10, 500), (11.60, 500),
    (12.00, 500), (12.40, 250),
]
OPTIONAL_FILTERS = [(9.00, 500), (10.76, 200)]
FWHM_FACTOR = 2 * np.sqrt(2 * np.log(2))


def filter_design(include_optional: bool = False) -> pd.DataFrame:
    """Bandas de la figura: 10 filtros y, opcionalmente, 2 alternativas."""
    entries = [(mu, nm, False) for mu, nm in FILTERS]
    if include_optional:
        entries += [(mu, nm, True) for mu, nm in OPTIONAL_FILTERS]
    entries.sort(key=lambda entry: entry[0])
    result = pd.DataFrame(entries, columns=['centro_um', 'fwhm_nm', 'opcional'])
    result['fwhm_um'] = result['fwhm_nm'] / 1000.0
    result['centro_cm1'] = 10000.0 / result['centro_um']
    result['fwhm_cm1_aprox'] = 10000.0 * result['fwhm_um'] / result['centro_um']**2
    result['canal'] = [f'F{i:02d}_{mu:.2f}um' for i, mu in enumerate(result['centro_um'], 1)]
    return result[['canal', 'centro_um', 'fwhm_nm', 'fwhm_um',
                   'centro_cm1', 'fwhm_cm1_aprox', 'opcional']]


def grating_design(fwhm_um: float = 0.108, mode: str = 'constant_um') -> pd.DataFrame:
    """51 centros: 1300, 1290, ..., 800 cm^-1 (ambos extremos incluidos).

    mode='constant_um': FWHM de 0.108 µm en cada posición.
    mode='constant_cm1': FWHM de 10.8 cm^-1 en cada posición.
    """
    wn = np.arange(1300, 799, -10, dtype=float)
    assert wn.size == 51
    mu = 10000.0 / wn
    if mode == 'constant_um':
        widths = np.full(wn.size, fwhm_um, dtype=float)
    elif mode == 'constant_cm1':
        widths = 10.8 * mu**2 / 10000.0
    else:
        raise ValueError("mode debe ser 'constant_um' o 'constant_cm1'")
    return pd.DataFrame({
        'canal': [f'G{i:02d}_{int(nu)}cm-1' for i, nu in enumerate(wn, 1)],
        'centro_um': mu,
        'fwhm_nm': widths * 1000,
        'fwhm_um': widths,
        'centro_cm1': wn,
        'fwhm_cm1_aprox': 10000.0 * widths / mu**2,
        'opcional': False,
    })


def _parse_axis(value) -> float:
    """Reconoce encabezados numéricos: '1020.5', '1020,5', '1020.5 cm-1'."""
    txt = str(value).strip().lower().replace(' ', '').replace(',', '.')
    txt = txt.replace('cm⁻¹', '').replace('cm^-1', '').replace('cm-1', '')
    if not re.fullmatch(r'(?:\d+(?:\.\d*)?|\.\d+)', txt):
        return np.nan
    val = float(txt)
    return val if val > 0 else np.nan


def load_spectra_csv(path, id_col: str = 'name') -> pd.DataFrame:
    """Acepta 3 formatos:

    A) ancho: name,800,801,... (filas = espectros)
    B) largo: name,wavenumber,absorbance (o value, signal, intensity)
    C) traspuesto: wavenumber,espectro_1,espectro_2,...

    Devuelve DataFrame (filas=espectros, columnas=float cm^-1).
    """
    df = pd.read_csv(path, encoding='utf-8-sig')
    df.columns = [str(c).strip() for c in df.columns]
    if df.empty:
        raise ValueError(f'CSV sin datos: {path}')
    if id_col not in df.columns:
        for alt in ['spectrum_id', 'spectrum_name', 'id', 'Name']:
            if alt in df.columns:
                df = df.rename(columns={alt: id_col})
                break
    wn_candidates = ['wavenumber', 'wave_number', 'wave_number_cm1', 'wn', 'cm-1', 'cm^-1']
    wn_col = next((c for c in wn_candidates if c in df.columns), None)
    val_candidates = ['absorbance', 'absorbancia', 'value', 'signal', 'intensity', 'transmittance', 'transmitancia']
    val_col = next((c for c in val_candidates if c in df.columns), None)

    if wn_col is not None and id_col in df.columns and val_col is not None:
        df[wn_col] = pd.to_numeric(df[wn_col], errors='coerce')
        df[val_col] = pd.to_numeric(df[val_col], errors='coerce')
        if df[[id_col, wn_col]].duplicated().any():
            raise ValueError(f'Pares ({id_col}, {wn_col}) duplicados en {path}')
        out = df.pivot(index=id_col, columns=wn_col, values=val_col)
    elif wn_col is not None and id_col not in df.columns:
        out = df.set_index(wn_col).T
        out.columns = pd.to_numeric(out.columns, errors='coerce')
    else:
        if id_col not in df.columns:
            raise ValueError(f'No se identificó columna ID ({id_col}) en {path}. Columnas: {df.columns[:8].tolist()}')
        spectral_cols = {col: _parse_axis(col) for col in df.columns}
        spectral_cols = {col: w for col, w in spectral_cols.items() if np.isfinite(w)}
        if not spectral_cols:
            raise ValueError(f'No hay encabezados de número de onda en {path}')
        if df[id_col].duplicated().any():
            raise ValueError(f'ID de espectro duplicado en {path}; requiere ID único')
        out = df.set_index(id_col)[list(spectral_cols)].rename(columns=spectral_cols)
    out.index = out.index.map(str)
    out.index.name = id_col
    out.columns = pd.Index(pd.to_numeric(out.columns, errors='coerce'), name='cm-1')
    out = out.loc[:, np.isfinite(out.columns)]
    if out.columns.duplicated().any():
        raise ValueError(f'Números de onda duplicados en {path}')
    out = out.apply(pd.to_numeric, errors='coerce').sort_index(axis=1)
    if out.shape[1] < 20 or len(out) < 1:
        raise ValueError(f'Pocos datos espectrales en {path}: {out.shape}')
    return out



def load_segmented_sources(sources: dict, id_col: str = 'name',
                 step_cm1: float = 1.0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Une espectros en las columnas comunes, incluso si la grilla está segmentada.


    sources = {'UC': {'spectra': '...', 'metadata': '...'}, ...}
    metadata es opcional, pero necesaria para evaluar clusters con etiquetas.
    """
    if step_cm1 <= 0:
        raise ValueError('step_cm1 debe ser positivo')
    raw, meta = [], []
    for site, paths in sources.items():
        spectra = load_spectra_csv(paths['spectra'], id_col=id_col)
        if spectra.isna().any().any():
            raise ValueError(f'{site}: espectros contienen NaN. Verificar espectros incompletos antes de interpolar.')
        if (spectra.to_numpy() < 0).any():
            warnings.warn(f'{site}: valores negativos; son válidos en absorbancia corregida, pero no en transmitancia.')
        source_meta = pd.DataFrame({id_col: spectra.index.astype(str)})
        if paths.get('metadata'):
            from_csv = pd.read_csv(paths['metadata'], encoding='utf-8-sig')
            from_csv.columns = [str(c).strip() for c in from_csv.columns]
            if id_col not in from_csv:
                raise ValueError(f'{site}: falta {id_col} en metadatos')
            from_csv[id_col] = from_csv[id_col].astype(str)
            if from_csv[id_col].duplicated().any():
                raise ValueError(f'{site}: metadatos duplicados por {id_col}')
            source_meta = source_meta.merge(from_csv, on=id_col, how='left', validate='one_to_one')
        source_meta['site'] = source_meta.get('origen', site).astype(str)
        source_meta['sample_id'] = source_meta['site'] + '::' + source_meta[id_col].astype(str)
        spectra.index = source_meta['sample_id'].to_numpy()
        raw.append(spectra)
        meta.append(source_meta.set_index('sample_id'))
    common_columns = sorted(set.intersection(*(set(spectra.columns) for spectra in raw)), reverse=True)
    if len(common_columns) < 3:
        raise ValueError('Se necesitan al menos tres columnas espectrales comunes')
    X = pd.concat([
        spectra.loc[:, common_columns] for spectra in raw
    ])
    M = pd.concat(meta).loc[X.index]
    if not np.isfinite(X.to_numpy()).all():
        raise ValueError('Los espectros cargados deben ser finitos')
    print(f'Cargados {len(X)} espectros ({M.site.value_counts().to_dict()}) '
          f'en {len(common_columns)} columnas espectrales comunes, posiblemente segmentadas')
    return X, M


def _quadrature_weights(x: np.ndarray) -> np.ndarray:
    """Pesos para regla trapezoidal en una malla arbitraria creciente."""
    dx = np.diff(x)
    if np.any(dx <= 0):
        raise ValueError('El eje debe ser estrictamente creciente')
    w = np.empty(x.size)
    w[0] = dx[0] / 2
    w[-1] = dx[-1] / 2
    w[1:-1] = (dx[:-1] + dx[1:]) / 2
    return w


def instrument_response(wavenumbers_cm1: np.ndarray,
                        design: pd.DataFrame) -> tuple[np.ndarray, pd.DataFrame]:
    """Matriz de promediado óptico R, columnas sobre absorbancia FTIR en nu.

    R integra en LONGITUD DE ONDA d(lambda), no d(nu).
    Si nu es muestreado uniformemente, d(lambda) ~ 10000 / nu^2 d(nu).
    """
    wn = np.asarray(wavenumbers_cm1, dtype=float)
    if wn.ndim != 1 or wn.size < 3 or not np.isfinite(wn).all() or np.any(wn <= 0):
        raise ValueError('Eje de número de onda inválido')
    wavelength = 10000.0 / wn
    order = np.argsort(wavelength)
    lam = wavelength[order]
    dlam = np.zeros_like(lam)
    gaps = np.diff(wn[order])
    segment_start = np.r_[True, np.abs(gaps) > 1.5 * np.maximum(np.abs(gaps[:-1]), 1).mean()]
    starts = np.flatnonzero(segment_start)
    ends = np.r_[starts[1:] - 1, lam.size - 1]
    for start, end in zip(starts, ends):
        if end - start >= 1:
            dlam[start:end + 1] = _quadrature_weights(lam[start:end + 1])
        else:
            dlam[start] = 1.0
    centers = design['centro_um'].to_numpy(dtype=float)
    widths = design['fwhm_um'].to_numpy(dtype=float)
    sigma = widths / FWHM_FACTOR
    gauss = np.exp(-0.5 * ((lam[None, :] - centers[:, None]) / sigma[:, None])**2)
    weighted = gauss * dlam[None, :]
    denom = weighted.sum(axis=1)
    if np.any(denom <= 0):
        raise ValueError('Una o más bandas no están cubiertas por el FTIR')
    response_sorted = weighted / denom[:, None]
    response = np.empty_like(response_sorted)
    response[:, order] = response_sorted
    # Fracción teórica de masa de la gaussiana dentro del eje del FTIR (sin renormalización).
    fraction = ndtr((lam.max() - centers) / sigma) - ndtr((lam.min() - centers) / sigma)
    info = design.copy()
    info['cobertura_teorica'] = fraction
    if (fraction < 0.95).any():
        affected = info.loc[fraction < 0.95, 'canal'].tolist()
        warnings.warn(f'Cobertura óptica <95% en {len(affected)} canal(es): {affected[:8]}. '
                      'Se renormalizan bandas truncadas; ampliar rango FTIR para mayor fidelidad.')
    return response, info


def simulate(X: pd.DataFrame, design: pd.DataFrame,
             signal_type: str = 'absorbance',
             add_noise_std_T: float = 0.0,
             random_state: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Simula medición por transmisión. Salida siempre en absorbancia efectiva.

    'absorbance' -> T=10**(-A); 'transmittance' -> T; 'percent_T' -> T/100.
    add_noise_std_T es el desvío estándar de ruido aditivo en fracción de transmitancia
    DESPUÉS de promediar ópticamente (0.0: simulación ideal sin ruido).
    """
    data = X.to_numpy(dtype=float)
    if not np.isfinite(data).all():
        raise ValueError('FTIR contiene NaN o valores infinitos')
    if signal_type == 'absorbance':
        with np.errstate(over='raise', invalid='raise'):
            T = np.power(10.0, -data)
    elif signal_type == 'transmittance':
        T = data.copy()
    elif signal_type == 'percent_T':
        T = data / 100.0
    else:
        raise ValueError("signal_type debe ser 'absorbance', 'transmittance' o 'percent_T'")
    if np.any((T <= 0) | (T > 1)):
        raise ValueError('Transmitancia fuera de (0, 1]; revisar tipo de señal/espectros')
    R, info = instrument_response(X.columns.to_numpy(dtype=float), design)
    yT = T @ R.T
    if add_noise_std_T > 0:
        yT += np.random.default_rng(random_state).normal(0, add_noise_std_T, size=yT.shape)
    yT = np.clip(yT, 1e-10, None)
    yA = -np.log10(yT)
    result = pd.DataFrame(yA, index=X.index, columns=design['canal'].to_list())
    return result, info


def raw_reference(X: pd.DataFrame, step: int = 2,
                  signal_type: str = 'absorbance') -> pd.DataFrame:
    """Referencia FTIR sobre los puntos medidos, preservando los segmentos."""
    raw = X.to_numpy(dtype=float)
    if signal_type == 'transmittance':
        raw = -np.log10(np.clip(raw, 1e-10, None))
    elif signal_type == 'percent_T':
        raw = -np.log10(np.clip(raw / 100., 1e-10, None))
    elif signal_type != 'absorbance':
        raise ValueError('signal_type no reconocido')
    return pd.DataFrame(raw, index=X.index,
                        columns=[f'R_{int(w)}' for w in X.columns])


def snv_rows(X) -> np.ndarray:
    """SNV por muestra. Evita sesgo de offsets/escala de los espectros."""
    x = np.asarray(X, dtype=float)
    mean = x.mean(axis=1, keepdims=True)
    sd = x.std(axis=1, keepdims=True)
    return (x - mean) / np.maximum(sd, 1e-12)


class SNVTransformer(BaseEstimator, TransformerMixin):
    def fit(self, X, y=None):
        return self
    def transform(self, X):
        return snv_rows(X)


def compare_clusters(features: dict[str, pd.DataFrame], metadata: pd.DataFrame,
                     label_col: str = 'species', n_clusters: int | None = None,
                     scaling: str = 'snv_standard') -> tuple[dict, pd.DataFrame]:
    """PCA (no supervisado), KMeans+ARI, silhouettes de etiqueta y origen.

    PCA se recalcula por setup: los ejes PC no son numéricamente comparables
    entre diferentes instrumentos. Comparar solapamiento/separación y métricas.
    """
    if label_col not in metadata:
        raise KeyError(f'No existe etiqueta {label_col!r} en metadatos. Opciones: {metadata.columns.tolist()}')
    labels = metadata[label_col].astype('string')
    results = {}
    table = []
    for name, data in features.items():
        samples = data.index
        y = labels.reindex(samples)
        site = metadata['site'].reindex(samples).astype(str)
        if y.isna().any():
            raise ValueError(f'Hay etiquetas faltantes ({label_col}) para {name}')
        if scaling == 'snv_standard':
            arr = StandardScaler().fit_transform(snv_rows(data.values))
        elif scaling == 'standard':
            arr = StandardScaler().fit_transform(data.values)
        else:
            raise ValueError('scaling no válido')
        if len(data) < 3 or arr.shape[1] < 2:
            raise ValueError(f'{name}: PCA requiere ≥3 muestras y ≥2 canales')
        pca = PCA(n_components=2, random_state=42)
        pcs = pca.fit_transform(arr)
        scores = pd.DataFrame(pcs, index=samples, columns=['PC1', 'PC2'])
        scores['label'] = y.to_numpy(dtype=str)
        scores['site'] = site.to_numpy()
        row = {'setup': name, 'n_muestras': len(data),
               'n_canales': data.shape[1],
               'varianza_PC1_pct': 100 * pca.explained_variance_ratio_[0],
               'varianza_PC2_pct': 100 * pca.explained_variance_ratio_[1]}
        k = n_clusters or y.nunique()
        if 2 <= k < len(data):
            kmeans = KMeans(n_clusters=k, n_init=20, random_state=42)
            cl = kmeans.fit_predict(arr)
            scores['cluster_kmeans'] = cl
            row['silhouette_kmeans'] = silhouette_score(arr, cl) if len(np.unique(cl)) > 1 else np.nan
            row['ARI_clase_vs_kmeans'] = adjusted_rand_score(y, cl)
        else:
            row.update({'silhouette_kmeans': np.nan, 'ARI_clase_vs_kmeans': np.nan})
        if 2 <= y.nunique() < len(y):
            row['silhouette_clase'] = silhouette_score(arr, y.to_numpy(dtype=str))
        else:
            row['silhouette_clase'] = np.nan
        if 2 <= site.nunique() < len(site):
            row['silhouette_sitio'] = silhouette_score(arr, site)
        else:
            row['silhouette_sitio'] = np.nan
        table.append(row)
        results[name] = {'scores': scores, 'pca': pca}
    return results, pd.DataFrame(table).set_index('setup')


def plot_clusters(results: dict, filename=None, label_col='species'):
    """PC1 vs PC2; color = grupo biológico; símbolo = sitio UC/UAI."""
    names = list(results)
    fig, axes = plt.subplots(1, len(names), figsize=(6 * len(names), 5), squeeze=False,
                             constrained_layout=True)
    labels = sorted(set().union(*(r['scores']['label'].unique() for r in results.values())))
    cmap = plt.get_cmap('tab20', max(len(labels), 2))
    colors = {lab: cmap(i) for i, lab in enumerate(labels)}
    symbols = ['o', '^', 's', 'D', 'P']
    sites = sorted(set().union(*(r['scores']['site'].unique() for r in results.values())))
    markers = {site: symbols[i % len(symbols)] for i, site in enumerate(sites)}
    for ax, (name, r) in zip(axes[0], results.items()):
        scr = r['scores']; pca = r['pca']
        for label in labels:
            for site in sites:
                sub = scr[(scr.label == label) & (scr.site == site)]
                if not sub.empty:
                    ax.scatter(sub.PC1, sub.PC2, c=[colors[label]], marker=markers[site],
                               s=37, alpha=0.82, label=f'{label} ({site})',
                               edgecolor='white', linewidth=0.25)
        ax.axhline(0, color='0.85', lw=0.7); ax.axvline(0, color='0.85', lw=0.7)
        ax.set(title=name, xlabel=f'PC1 ({pca.explained_variance_ratio_[0]:.1%})',
               ylabel=f'PC2 ({pca.explained_variance_ratio_[1]:.1%})')
    handles, labels_legend = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels_legend, title=f'{label_col} · sitio', loc='outside lower center',
               ncol=min(5, len(labels_legend)), fontsize=8)
    if filename:
        fig.savefig(filename, dpi=180, bbox_inches='tight')
    return fig


def plot_responses(X: pd.DataFrame, designs: dict[str, pd.DataFrame], filename=None):
    """Respuestas instrumentales gaussianas normalizadas (por canal)."""
    lam = np.linspace(7.55, 12.75, 1500)
    fig, axs = plt.subplots(len(designs), 1, figsize=(11, 3.2 * len(designs)),
                            sharex=True, constrained_layout=True, squeeze=False)
    for ax, (name, design) in zip(axs[:, 0], designs.items()):
        for _, d in design.iterrows():
            shape = np.exp(-0.5 * ((lam - d.centro_um) / (d.fwhm_um / FWHM_FACTOR))**2)
            ax.plot(lam, shape, lw=1.05, alpha=0.65 if len(design)>20 else 0.95)
        ax.set(ylabel='Respuesta relativa', title=name, ylim=(0, 1.07))
        ax.grid(alpha=0.2)
    axs[-1, 0].set_xlabel('Longitud de onda (µm)')
    if filename:
        fig.savefig(filename, dpi=180, bbox_inches='tight')
    return fig


def evaluate_group_cv(features: dict[str, pd.DataFrame], metadata: pd.DataFrame,
                      label_col: str, group_col: str = 'isolate',
                      max_splits: int = 5) -> pd.DataFrame:
    """Evaluación supervisada exploratoria sin fuga entre réplicas de aislado.

    Solo ejecuta si hay ≥2 aislados distintos por clase. No sustituye validación
    externa; site y protocolo pueden ser fuentes de confusión.
    """
    rows = []
    if group_col not in metadata:
        warnings.warn(f'Sin {group_col}: se omite validación supervisada por aislado')
        return pd.DataFrame()
    for name, X in features.items():
        labs = metadata.loc[X.index, label_col].astype(str)
        groups = metadata.loc[X.index, group_col].astype(str)
        grouped = pd.DataFrame({'y': labs.to_numpy(), 'g': groups.to_numpy()}).drop_duplicates()
        n_by_class = grouped.groupby('y')['g'].nunique()
        if labs.nunique() < 2 or n_by_class.min() < 2:
            rows.append({'setup': name, 'balanced_accuracy_cv': np.nan,
                         'std': np.nan, 'folds': 0})
            continue
        n = min(max_splits, int(n_by_class.min()))
        splits = StratifiedGroupKFold(n_splits=n, shuffle=True, random_state=42)
        scores = []
        for tr, te in splits.split(X.values, labs.to_numpy(), groups.to_numpy()):
            if set(labs.iloc[tr]) != set(labs.iloc[te]):
                continue
            pipeline = make_pipeline(SNVTransformer(), StandardScaler(),
                                     LogisticRegression(max_iter=3000, class_weight='balanced'))
            pipeline.fit(X.iloc[tr].values, labs.iloc[tr].to_numpy())
            predictions = pipeline.predict(X.iloc[te].values)
            scores.append(balanced_accuracy_score(labs.iloc[te], predictions))
        rows.append({'setup': name,
                     'balanced_accuracy_cv': np.mean(scores) if scores else np.nan,
                     'std': np.std(scores) if scores else np.nan,
                     'folds': len(scores)})
    return pd.DataFrame(rows).set_index('setup')


def export_results(out_dir, metadata: pd.DataFrame, features: dict,
                   designs: dict, scores=None, metrics=None, cv=None) -> Path:
    outdir = Path(out_dir)
    outdir.mkdir(exist_ok=True, parents=True)
    metadata.to_csv(outdir / 'metadata_muestras.csv', index_label='sample_id')
    for key, value in features.items():
        value.to_csv(outdir / f'espectros_{key}.csv', index_label='sample_id')
    for key, value in designs.items():
        value.to_csv(outdir / f'canales_{key}.csv', index=False)
    if scores:
        for key, result in scores.items():
            result['scores'].to_csv(outdir / f'clusters_PCA_{key}.csv', index_label='sample_id')
    if metrics is not None:
        metrics.to_csv(outdir / 'comparacion_clusters.csv', index_label='setup')
    if cv is not None and not cv.empty:
        cv.to_csv(outdir / 'validacion_por_aislado.csv', index_label='setup')
    return outdir


def evaluate_cross_site(features: dict[str, pd.DataFrame], metadata: pd.DataFrame,
                        label_col: str = 'species',
                        isolate_col: str = 'isolate') -> pd.DataFrame:
    """Transferencia UC → UAI y UAI → UC (solo clases compartidas).

    Entrena el escalador y clasificador SOLO en el centro de origen.
    Si los mismos aislados están en ambos centros, el resultado NO prueba
    generalización a aislados nuevos; se registra el número compartido.
    """
    sites = list(metadata['site'].dropna().unique())
    rows = []
    for name, X in features.items():
        for source in sites:
            for target in sites:
                if source == target:
                    continue
                train_i = metadata.index[metadata['site'] == source].intersection(X.index)
                test_i = metadata.index[metadata['site'] == target].intersection(X.index)
                train_y = metadata.loc[train_i, label_col]
                test_y = metadata.loc[test_i, label_col]
                if (len(train_i) < 3 or len(test_i) < 2 or train_y.isna().any() or
                        test_y.isna().any() or train_y.nunique() < 2 or
                        not set(test_y.unique()).issubset(set(train_y.unique()))):
                    rows.append({'setup': name, 'entrenamiento': source, 'prueba': target,
                                 'balanced_accuracy': np.nan, 'n_prueba': len(test_i),
                                 'aislados_compartidos': np.nan,
                                 'nota': 'No hay clases compatibles/suficientes'})
                    continue
                pipe = make_pipeline(SNVTransformer(), StandardScaler(),
                                     LogisticRegression(max_iter=3000, class_weight='balanced'))
                pipe.fit(X.loc[train_i].values, train_y.astype(str).values)
                pred = pipe.predict(X.loc[test_i].values)
                overlap = np.nan
                if isolate_col in metadata:
                    a = set(metadata.loc[train_i, isolate_col].dropna().astype(str))
                    b = set(metadata.loc[test_i, isolate_col].dropna().astype(str))
                    overlap = len(a & b)
                rows.append({'setup': name, 'entrenamiento': source, 'prueba': target,
                             'balanced_accuracy': balanced_accuracy_score(test_y.astype(str), pred),
                             'n_prueba': len(test_i), 'aislados_compartidos': overlap,
                             'nota': 'Aislados repetidos entre sitios' if overlap else 'Sitios separados'})
    return pd.DataFrame(rows)
