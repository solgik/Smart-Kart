# SmartCart

카트 화면과 휴대폰 앱을 제공하는 한국어 시뮬레이션 프로젝트입니다.

## 실행

```powershell
cd C:\python\SmartCart
py app.py
```

- 휴대폰 앱: http://127.0.0.1:5000/
- 카트 화면: http://127.0.0.1:5000/cart
- QR 연결: http://127.0.0.1:5000/pair
- 시뮬레이션 콘솔: http://127.0.0.1:5000/simulator

휴대폰에서는 같은 네트워크에 있는 컴퓨터의 IP 주소를 사용하세요.
실제 모터나 센서는 연결되지 않으며 위치와 이동은 시뮬레이션입니다.
계정과 쇼핑 목록은 database/cart.db에 저장됩니다.
기존 기본 상품명과 지도 구역은 최초 실행 시 한국어로 변환됩니다.

## 검증

```powershell
py -m unittest discover -s tests -v
```

서드파티 라이선스는 static/vendor에 보관됩니다.
