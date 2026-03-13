from flask import Flask, request, jsonify
from torchvision import models, transforms
from PIL import Image
import torch
import io

app = Flask(__name__)
model = models.resnet18(pretrained=True)
model.eval()
LABELS = ["tench","goldfish","shark","frog","cat","dog","horse","elephant","bear","zebra"]
transform = transforms.Compose([
    transforms.Resize(256), transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize([0.485,0.456,0.406],[0.229,0.224,0.225])
])

@app.route('/predict', methods=['POST'])
def predict():
    file = request.files['img']
    img = Image.open(io.BytesIO(file.read())).convert('RGB')
    t = transform(img).unsqueeze(0)
    with torch.no_grad():
        out = model(t)
    idx = torch.argmax(out, 1).item()
    return jsonify(prediction=LABELS[idx % len(LABELS)])

@app.route('/')
def health():
    return jsonify(status='ok')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
