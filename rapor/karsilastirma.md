# Model karşılaştırması

- Laboratuvar: PlantVillage test kümesi, yaprak bazlı bölme (8052 görüntü)
- Saha: PlantDoc test kümesi (236 görüntü, PlantVillage sınıflarına eşlenmiş)
- Süreler: tek görüntü (batch=1), 224x224

| Model | Lab doğruluk | Lab F1 | Saha doğruluk | Saha F1 | Parametre | Boyut | CPU süresi | GPU (MPS) süresi |
|---|---|---|---|---|---|---|---|---|
| mobilenet_v3_large (PlantVillage) | %99.55 | 0.995 | %30.93 | 0.225 | 4.3 M | 17.2 MB | 38.6 ms | 3.5 ms |
| resnet50 (PlantVillage) | %99.29 | 0.991 | %35.17 | 0.233 | 23.6 M | 94.7 MB | 15.7 ms | 7.3 ms |
| mobilenet_v3_large (saha ince ayarlı) | %98.97 | 0.986 | %63.98 | 0.579 | 4.3 M | 17.2 MB | 38.4 ms | 3.7 ms |
| resnet50 (saha ince ayarlı) | %98.51 | 0.980 | %67.37 | 0.649 | 23.6 M | 94.7 MB | 12.9 ms | 7.4 ms |
