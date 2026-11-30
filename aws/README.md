# Capa Cloud: S3 + SageMaker Training Job

Esta carpeta contiene los entregables de la **capa de almacenamiento y entrenamiento cloud**:

| Archivo | Función |
|---|---|
| `prepare_data.py` | Genera `train.csv`, `test.csv` y `catalogo_shopify.csv` en `aws/data/`. |
| `upload_data.py` | Sube esos tres CSV a `s3://<bucket>/<prefix>/data/`. |
| `train_pytorch.py` | Training Job de SageMaker: entrena `HybridRecommenderNet`, escribe `model.pth`, `metrics.json` y `model.tar.gz`. |
| `launch_training.py` | Crea el Training Job con boto3 (sin endpoints administrados). |
| `download_artifact.py` | Descarga `model.tar.gz`, extrae `model.pth` a `model/` e imprime su fingerprint. |

## Flujo

```bash
pip install -r aws/requirements.txt

python aws/prepare_data.py
python aws/upload_data.py --bucket MI_BUCKET --prefix recsys/data

python aws/launch_training.py \
  --role arn:aws:iam::...:role/SageMakerRole \
  --image 123456789012.dkr.ecr.us-east-1.amazonaws.com/recsys-cpu:latest \
  --bucket MI_BUCKET --prefix recsys --wait

python aws/download_artifact.py --bucket MI_BUCKET --key recsys/output/model.tar.gz
```

`train_pytorch.py` también se puede ejecutar localmente para validar el entrenamiento:

```bash
python aws/prepare_data.py
python aws/train_pytorch.py --train-dir aws/data --test-dir aws/data --model-dir aws/data
```

## Métricas y artefacto

El Training Job reporta **Accuracy, Precision, Recall y F1-Score** en `metrics.json`
(además de `test_loss`, hiperparámetros y fingerprint). El artefacto empaquetado
`model.tar.gz` contiene `model.pth` y `metrics.json`.

La política académica **VocLabPolicy3 restringe el despliegue de endpoints administrados
en SageMaker**: por eso el modelo se entrena en la nube pero se descarga al volumen
local/contenedor para servir inferencia sin costos recurrentes. La huella del artefacto
base utilizada en la demo es `f7d504e4f588`.
