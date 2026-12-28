# Model testleri

- Model: resnet50 (20261207_1211_yaprak_saha), cihaz: mps
- Laboratuvar örneği: 300 PlantVillage test görüntüsü (rastgele, tohum 1)
- Saha: 236 PlantDoc test görüntüsü
- Güven eşiği: %60 (altında arayüz "uzmana danışın" uyarısı verir)

## 1. Laboratuvar ve saha

| Küme | Doğruluk | Ortalama güven | Eşik altı oranı |
|---|---|---|---|
| Laboratuvar | %99.3 | %89.8 | %2.0 |
| Saha | %67.4 | %73.1 | %26.3 |

## 2. Bozulmalara dayanıklılık (laboratuvar örneği)

| Bozulma | Doğruluk | Ortalama güven | Eşik altı oranı |
|---|---|---|---|
| Orijinal | %99.3 | %89.8 | %2.0 |
| Karanlık (%50) | %98.0 | %88.7 | %2.7 |
| Aydınlık (%150) | %98.7 | %89.3 | %2.0 |
| 90° döndürülmüş | %98.0 | %88.4 | %2.7 |
| Bulanık | %63.0 | %62.3 | %45.7 |
| JPEG kalite 15 | %91.0 | %81.6 | %13.3 |
| Yakın çekim (%60) | %92.7 | %76.9 | %20.7 |

## 3. Alakasız görüntüler

Model her girdiyi 38 sınıftan birine atar. Burada istenen, güvenin eşiğin altında kalmasıdır.

| Görüntü | En olası sınıf | Güven | Eşiğin altında mı? |
|---|---|---|---|
| Düz beyaz | Tomato___healthy | %13.1 (en yüksek) | evet |
| Düz siyah | Tomato___Tomato_Yellow_Leaf_Curl_Virus | %22.5 (en yüksek) | evet |
| Düz yeşil | Tomato___healthy | %16.6 (en yüksek) | evet |
| Rastgele gürültü (10 adet) | Corn_(maize)___Common_rust_ | %58.4 (en yüksek) | evet |

## 4. Süre

Tek görüntü (ön işleme dahil, mps): ortanca 8.7 ms, en kötü 9.8 ms (30 deneme)

_Testlerin toplam süresi: 21 sn_
