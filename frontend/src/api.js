import axios from 'axios';

const API_BASE_URL = 'http://localhost:8000';

export const analyzeFiles = async (files) => {
    const formData = new FormData();

    for (let i = 0; i < files.length; i++) {
        formData.append('files', files[i]);
    }

    try {
        const response = await axios.post(`${API_BASE_URL}/analyze`, formData, {
            headers: {
                'Content-Type': 'multipart/form-data',
            },
            timeout: 600000, // 10 minutes timeout
        });

        return response.data;
    } catch (error) {
        throw new Error(error.response?.data?.detail || error.message || 'Analysis failed');
    }
};

export const previewFiles = async (files) => {
    const formData = new FormData();
    for (let i = 0; i < files.length; i++) {
        formData.append('files', files[i]);
    }
    try {
        const response = await axios.post(`${API_BASE_URL}/preview`, formData, {
            headers: { 'Content-Type': 'multipart/form-data' },
            timeout: 60000,
        });
        return response.data;
    } catch (error) {
        throw new Error(error.response?.data?.detail || error.message || 'Preview failed');
    }
};

export const chatWithAI = async (message, analysisContext, sessionId = null) => {
    try {
        const response = await axios.post(`${API_BASE_URL}/chat`, {
            message,
            analysis_context: analysisContext,
            session_id: sessionId
        });
        return response.data;
    } catch (error) {
        throw new Error(error.response?.data?.detail || error.message || 'Chat failed');
    }
};

export const checkHealth = async () => {
    try {
        const response = await axios.get(`${API_BASE_URL}/health`);
        return response.data;
    } catch (error) {
        throw new Error('Backend is not reachable');
    }
};

// ── NL Chart Explorer API ──
export const queryNLChart = async (query, sessionId) => {
    try {
        const response = await axios.post(`${API_BASE_URL}/nl-chart`, {
            query,
            session_id: sessionId
        });
        return response.data;
    } catch (error) {
        return {
            status: 'chart_not_possible',
            reason: error.response?.data?.reason || error.message || 'Chart generation failed'
        };
    }
};

export const getNLChartSuggestions = async (sessionId) => {
    try {
        const response = await axios.get(`${API_BASE_URL}/nl-chart/suggestions/${sessionId}`);
        return response.data;
    } catch (error) {
        return { suggestions: [] };
    }
};

// ── RAG Document Search ──
export const ragQuery = async (query, sessionId, nResults = 5) => {
    try {
        const response = await axios.post(`${API_BASE_URL}/rag-query`, {
            query,
            session_id: sessionId,
            n_results: nResults,
        });
        return response.data;
    } catch (error) {
        return {
            status: 'error',
            message: error.response?.data?.message || error.message || 'RAG query failed',
            sources: [],
        };
    }
};

export const ragStatus = async (sessionId) => {
    try {
        const response = await axios.get(`${API_BASE_URL}/rag-status/${sessionId}`);
        return response.data;
    } catch (error) {
        return { ready: false, chunks: 0, message: 'Status check failed' };
    }
};

// ── PDF Export ──
export const exportPDF = async (sessionId) => {
    try {
        const response = await axios.get(`${API_BASE_URL}/export-pdf/${sessionId}`, {
            responseType: 'blob',
            timeout: 60000,
        });
        // Trigger browser download
        const url = window.URL.createObjectURL(
            new Blob([response.data], { type: 'application/pdf' })
        );
        const link = document.createElement('a');
        link.href = url;
        const disposition = response.headers['content-disposition'];
        const filename = disposition
            ? disposition.split('filename=')[1]?.replace(/"/g, '') || 'financial_report.pdf'
            : 'financial_report.pdf';
        link.setAttribute('download', filename);
        document.body.appendChild(link);
        link.click();
        link.remove();
        window.URL.revokeObjectURL(url);
        return { success: true };
    } catch (error) {
        const msg = error.response?.data?.detail || error.message || 'PDF export failed';
        throw new Error(msg);
    }
};

