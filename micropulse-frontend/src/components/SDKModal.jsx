import { useState } from 'react';
import { downloadSDK } from '../api/services';

export default function SDKModal({ service, onClose }) {
  const [activeTab, setActiveTab] = useState('python');
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState('');

  const handleDownload = async () => {
    setDownloading(true);
    setDownloadError('');
    try {
      await downloadSDK(service.id, activeTab);   // ← uses Axios with token
    } catch (err) {
      setDownloadError('Download failed. Please try again.');
      console.error('SDK download error:', err);
    } finally {
      setDownloading(false);
    }
  };

  const pythonSnippet = `pip install requests psutil

from micropulse_sdk import MicroPulseSDK
sdk = MicroPulseSDK()
sdk.start()`;

  const nodejsSnippet = `npm install axios

const { MicroPulseSDK } = require('./micropulse_sdk');
const sdk = new MicroPulseSDK();
sdk.start();`;

  return (
    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
      <div className="bg-gray-900 border border-gray-700 rounded-2xl w-full max-w-2xl shadow-2xl">

        {/* Header */}
        <div className="p-6 border-b border-gray-700">
          <h2 className="text-xl font-bold text-white">🎉 Service Created!</h2>
          <p className="text-gray-400 mt-1">Here's your SDK to embed into your service.</p>
        </div>

        {/* Tab Switcher */}
        <div className="flex gap-2 p-6 pb-0">
          {['python', 'nodejs'].map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                activeTab === tab
                  ? 'bg-blue-600 text-white'
                  : 'bg-gray-800 text-gray-400 hover:text-white'
              }`}
            >
              {tab === 'python' ? '🐍 Python' : '🟢 Node.js'}
            </button>
          ))}
        </div>

        {/* Code Snippet */}
        <div className="p-6">
          <pre className="bg-gray-950 border border-gray-700 rounded-lg p-4 text-sm text-green-400 overflow-x-auto whitespace-pre-wrap">
            {activeTab === 'python' ? pythonSnippet : nodejsSnippet}
          </pre>
        </div>

        {/* API Key */}
        <div className="px-6 pb-4">
          <div className="bg-yellow-900/30 border border-yellow-700 rounded-lg p-3">
            <p className="text-yellow-400 text-xs font-semibold mb-1">🔑 API Key — Keep this secret!</p>
            <div className="flex items-center gap-2">
              <code className="text-yellow-300 text-sm flex-1 break-all">{service.api_key}</code>
              <button
                onClick={() => navigator.clipboard.writeText(service.api_key)}
                className="text-xs bg-yellow-700 hover:bg-yellow-600 text-white px-2 py-1 rounded"
              >
                Copy
              </button>
            </div>
          </div>
        </div>

        {/* Download Error */}
        {downloadError && (
          <div className="px-6 pb-2">
            <p className="text-red-400 text-sm">{downloadError}</p>
          </div>
        )}

        {/* Action Buttons */}
        <div className="flex gap-3 p-6 pt-2 border-t border-gray-700">
          {/* ✅ This uses Axios — NOT window.open or <a href> */}
          <button
            onClick={handleDownload}
            disabled={downloading}
            className="flex-1 bg-blue-600 hover:bg-blue-500 disabled:bg-blue-900 disabled:cursor-not-allowed text-white py-2 px-4 rounded-lg font-medium transition-colors"
          >
            {downloading
              ? '⏳ Downloading...'
              : `⬇️ Download ${activeTab === 'python' ? 'micropulse_sdk.py' : 'micropulse_sdk.js'}`
            }
          </button>
          <button
            onClick={onClose}
            className="px-4 py-2 bg-gray-700 hover:bg-gray-600 text-white rounded-lg font-medium transition-colors"
          >
            I've added the SDK ✓
          </button>
        </div>

      </div>
    </div>
  );
}
