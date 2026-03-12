# 🚀 Quick Setup Guide

## ✅ Completed Steps

1. ✅ **Backend dependencies installed** (FastAPI, pandas, ChromaDB, etc.)
2. ✅ **Ollama installed** (Used for local embeddings)
3. ✅ **Project structure created**
4. ✅ **Groq API Key** (Required for high-speed analysis)

## ⚠️ Required: Install Node.js

The frontend requires Node.js to run. Please install it:

### Option 1: Download from Official Website
1. Visit: https://nodejs.org/
2. Download the **LTS version** (recommended)
3. Run the installer
4. Verify installation: `node --version` and `npm --version`

### Option 2: Using Winget (Windows Package Manager)
```powershell
winget install OpenJS.NodeJS.LTS
```

### Option 3: Using Chocolatey
```powershell
choco install nodejs-lts
```

## 📦 After Installing Node.js

Run these commands:

```powershell
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Go back to project root
cd ..
```

## ▶️ Running the Application

### Method 1: Automatic (Recommended)
```powershell
.\run.ps1
```

### Method 2: Manual

**Terminal 1 - Backend:**
```powershell
cd backend
python main.py
```

**Terminal 2 - Frontend:**
```powershell
cd frontend
npm run dev
```

## 🧪 Testing the Backend Only (No Node.js Required)

You can test the backend API directly:

```powershell
# Start backend
cd backend
python main.py
```

Then visit: http://localhost:8000/docs

This will show the FastAPI interactive documentation where you can:
- Upload files
- Test the /analyze endpoint
- See the JSON response

## 📊 Sample Data

A sample CSV file is included: `sample_data.csv`

It contains monthly revenue, expenses, and profit data for testing.

## 🔍 Verify Everything Works

### 1. Check Ollama
```powershell
ollama list
# Should show llama3.1:8b
```

### 2. Check Python Dependencies
```powershell
python -c "import fastapi, pandas, matplotlib; print('All imports successful!')"
```

### 3. Check Backend
```powershell
cd backend
python main.py
# Should start on http://localhost:8000
```

### 4. Check Frontend (after Node.js installation)
```powershell
cd frontend
npm run dev
# Should start on http://localhost:3000
```

## 🎯 Next Steps

1. **Install Node.js** (see above)
2. **Install frontend dependencies**: `cd frontend && npm install`
3. **Run the application**: `.\run.ps1`
4. **Open browser**: http://localhost:3000
5. **Upload sample_data.csv** and click "Analyze Data"

## 📝 Notes

- Backend runs on port **8000**
- Frontend runs on port **3000**
- Ollama API runs on port **11434**
- Make sure all ports are available

## ❓ Troubleshooting

### "Groq API connection error"
1. Verify your API key is correctly set in your environment variables: `GROQ_API_KEY`
2. Check your internet connection (Groq requires external API access, unlike Ollama).

### "Ollama connection error"
```powershell
# Check if Ollama is running (used for local embeddings)
ollama list
```

### "Port already in use"
```powershell
# Find process using port 8000
netstat -ano | findstr :8000

# Kill the process (replace PID with actual process ID)
taskkill /PID <PID> /F
```

### Backend imports fail
```powershell
# Reinstall dependencies
pip install --upgrade fastapi uvicorn python-multipart pandas openpyxl PyPDF2 python-docx matplotlib requests pydantic numpy chromadb reportlab groq
```

## 🎉 You're All Set!

Once Node.js is installed and frontend dependencies are ready, you'll have a fully functional AI-powered financial analyst running locally!
