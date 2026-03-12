import React, { useRef } from 'react';

function FileUpload({ onFilesSelected, files }) {
    const fileInputRef = useRef(null);

    const handleFileChange = (e) => {
        const selectedFiles = Array.from(e.target.files);
        onFilesSelected(selectedFiles);
    };

    const handleDrop = (e) => {
        e.preventDefault();
        const droppedFiles = Array.from(e.dataTransfer.files);
        onFilesSelected(droppedFiles);
    };

    const handleDragOver = (e) => {
        e.preventDefault();
    };

    const handleClick = () => {
        fileInputRef.current.click();
    };

    const removeFile = (index) => {
        const newFiles = files.filter((_, i) => i !== index);
        onFilesSelected(newFiles);
    };

    return (
        <div className="file-upload-section">
            <div
                className="drop-zone"
                onClick={handleClick}
                onDrop={handleDrop}
                onDragOver={handleDragOver}
            >
                <div className="drop-zone-content">
                    <div className="upload-icon">📁</div>
                    <h3>Drop files here or click to browse</h3>
                    <p>Supports: CSV, Excel, PDF, Word, Text documents</p>
                </div>
                <input
                    ref={fileInputRef}
                    type="file"
                    multiple
                    accept=".csv,.xlsx,.xls,.pdf,.docx,.txt"
                    onChange={handleFileChange}
                    style={{ display: 'none' }}
                />
            </div>

            {files.length > 0 && (
                <div className="selected-files">
                    <h4>Selected Files ({files.length})</h4>
                    <ul className="file-list">
                        {files.map((file, index) => (
                            <li key={index} className="file-item">
                                <span className="file-name">📄 {file.name}</span>
                                <span className="file-size">
                                    {(file.size / 1024).toFixed(2)} KB
                                </span>
                                <button
                                    className="remove-btn"
                                    onClick={(e) => {
                                        e.stopPropagation();
                                        removeFile(index);
                                    }}
                                >
                                    ✕
                                </button>
                            </li>
                        ))}
                    </ul>
                </div>
            )}
        </div>
    );
}

export default FileUpload;
