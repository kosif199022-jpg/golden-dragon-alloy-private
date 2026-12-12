import sys, numpy as np, cv2
src, out = sys.argv[1], sys.argv[2]; H = 700
cap = cv2.VideoCapture(src); fr = []; i = 0
n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); step = max(1, n // 120)
while True:
    ok = cap.grab()
    if not ok: break
    if i % step == 0:
        ok, f = cap.retrieve(); fr.append(f[:H])
    i += 1
S = np.stack(fr)                          # T,H,W,3
g = S.mean(axis=3)
# header presence score per frame: brightness of the 99th pct pixel in the header band
band = g[:, 250:650, 500:1060]
score = np.percentile(band.reshape(len(fr), -1), 99.5, axis=1)
keep = score >= np.percentile(score, 40)
P = np.percentile(S[keep], 20, axis=0).astype(np.uint8)
cv2.imwrite(out, P); print(src, len(fr), int(keep.sum()))
