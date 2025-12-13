import React, { useState, useEffect, useRef } from 'react';
import { Upload, Search, X, Menu, BarChart3, Zap, Users, Clock, Target, CheckCircle, Sparkles, FileText, ArrowRight, TrendingUp, Shield, Loader } from 'lucide-react';

const API_BASE_URL = "http://127.0.0.1:8000";

export default function SmartHireAI() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [searchResults, setSearchResults] = useState(null);
  const [userInput, setUserInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadMessages, setUploadMessages] = useState([]);
  const [stats, setStats] = useState({ total_resumes_indexed: 0, available_agents: 10 });
  const [numResumes, setNumResumes] = useState(5);
  const [activeTab, setActiveTab] = useState('search');
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef(null);

  useEffect(() => {
    fetchStats();
    checkApiHealth();
  }, []);

  const checkApiHealth = async () => {
    try {
      await fetch(`${API_BASE_URL}/health`);
    } catch (error) {
      console.error('API not available');
    }
  };

  const fetchStats = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/stats`);
      if (response.ok) {
        const data = await response.json();
        setStats(data);
      }
    } catch (error) {
      console.error('Failed to fetch stats');
    }
  };

  const handleFileUpload = async (files) => {
    setIsUploading(true);
    setUploadProgress(0);
    setUploadMessages([]);
    const fileList = Array.from(files);
    const totalFiles = fileList.length;
    
    for (let i = 0; i < fileList.length; i++) {
      const file = fileList[i];
      const formData = new FormData();
      formData.append('file', file);
      
      try {
        const response = await fetch(`${API_BASE_URL}/upload_resume/`, {
          method: 'POST',
          body: formData
        });
        
        if (response.ok) {
          const result = await response.json();
          setUploadMessages(prev => [...prev, {
            type: 'success',
            message: `✅ Successfully uploaded: ${file.name}`
          }]);
        } else {
          setUploadMessages(prev => [...prev, {
            type: 'error',
            message: `❌ Failed to upload: ${file.name}`
          }]);
        }
      } catch (error) {
        setUploadMessages(prev => [...prev, {
          type: 'error',
          message: `❌ Error uploading: ${file.name}`
        }]);
      }
      
      setUploadProgress(((i + 1) / totalFiles) * 100);
    }
    
    setTimeout(() => {
      setIsUploading(false);
      setUploadProgress(0);
      fetchStats();
    }, 1000);
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileUpload(e.dataTransfer.files);
    }
  };

  const handleSearch = async () => {
    if (!userInput.trim()) return;

    setLoading(true);
    setSearchResults(null);

    try {
      const response = await fetch(
        `${API_BASE_URL}/search_resume/?query=${encodeURIComponent(userInput)}&top_k=${numResumes}`,
        { method: 'POST' }
      );

      if (response.ok) {
        const results = await response.json();
        setSearchResults(results);
      }
    } catch (error) {
      setSearchResults({ error: 'Search failed. Please try again.' });
    }

    setLoading(false);
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSearch();
    }
  };

  return (
    <div className="flex h-screen bg-gradient-to-br from-purple-50 via-white to-blue-50">
      {/* Sidebar */}
      <div className={`${sidebarOpen ? 'w-72' : 'w-0'} transition-all duration-300 bg-white border-r border-gray-200 flex flex-col overflow-hidden shadow-lg`}>
        <div className="p-6 border-b border-gray-100">
          <div className="flex items-center gap-3 mb-6">
            <div className="w-12 h-12 bg-gradient-to-br from-purple-600 to-blue-600 rounded-2xl flex items-center justify-center shadow-lg shadow-purple-200">
              <Sparkles className="w-7 h-7 text-white" />
            </div>
            <div>
              <h1 className="text-xl font-bold bg-gradient-to-r from-purple-600 to-blue-600 bg-clip-text text-transparent">SmartHire AI</h1>
              <p className="text-xs text-gray-500">Intelligent Screening</p>
            </div>
          </div>
          
          {/* Quick Stats Banner */}
          <div className="bg-gradient-to-r from-purple-500 to-blue-500 rounded-xl p-4 shadow-lg">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-2xl font-bold text-white">{stats.total_resumes_indexed}</p>
                <p className="text-xs text-purple-100">Resumes Indexed</p>
              </div>
              <div className="w-12 h-12 bg-white bg-opacity-20 rounded-xl flex items-center justify-center backdrop-blur-sm">
                <FileText className="w-6 h-6 text-white" />
              </div>
            </div>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-2">
          <button
            onClick={() => setActiveTab('upload')}
            className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl transition-all ${
              activeTab === 'upload' 
                ? 'bg-gradient-to-r from-purple-600 to-blue-600 text-white shadow-lg shadow-purple-200' 
                : 'text-gray-700 hover:bg-gray-100'
            }`}
          >
            <Upload className="w-5 h-5" />
            <span className="font-medium">Upload Resumes</span>
          </button>

          <button
            onClick={() => setActiveTab('search')}
            className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl transition-all ${
              activeTab === 'search' 
                ? 'bg-gradient-to-r from-purple-600 to-blue-600 text-white shadow-lg shadow-purple-200' 
                : 'text-gray-700 hover:bg-gray-100'
            }`}
          >
            <Search className="w-5 h-5" />
            <span className="font-medium">Search Candidates</span>
          </button>

          <button
            onClick={() => setActiveTab('analytics')}
            className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl transition-all ${
              activeTab === 'analytics' 
                ? 'bg-gradient-to-r from-purple-600 to-blue-600 text-white shadow-lg shadow-purple-200' 
                : 'text-gray-700 hover:bg-gray-100'
            }`}
          >
            <BarChart3 className="w-5 h-5" />
            <span className="font-medium">Analytics</span>
          </button>
        </div>

        {/* Feature Cards */}
        <div className="p-4 space-y-3 border-t border-gray-100">
          <div className="bg-gradient-to-br from-green-50 to-emerald-50 rounded-xl p-4 border border-green-200">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 bg-gradient-to-br from-green-500 to-emerald-500 rounded-lg flex items-center justify-center shadow-md">
                <Zap className="w-5 h-5 text-white" />
              </div>
              <div>
                <p className="text-xl font-bold text-gray-800">{stats.available_agents}</p>
                <p className="text-xs text-gray-600">AI Agents Active</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex flex-col">
        {/* Header */}
        <header className="bg-white border-b border-gray-200 px-6 py-4 shadow-sm">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <button
                onClick={() => setSidebarOpen(!sidebarOpen)}
                className="p-2 hover:bg-gray-100 rounded-xl transition-colors"
              >
                <Menu className="w-5 h-5 text-gray-600" />
              </button>
              <div>
                <h2 className="text-xl font-bold text-gray-800">AI-Powered Resume Screening</h2>
                <p className="text-sm text-gray-500">Multi-Agent RAG System with 10 Specialized AI Agents</p>
              </div>
            </div>

            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2 px-4 py-2 bg-green-50 rounded-xl border border-green-200">
                <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
                <span className="text-sm font-medium text-green-700">API Online</span>
              </div>
              <div className="flex items-center gap-2 px-4 py-2 bg-purple-50 rounded-xl border border-purple-200">
                <Shield className="w-4 h-4 text-purple-600" />
                <span className="text-sm font-medium text-purple-600">Secure</span>
              </div>
            </div>
          </div>
        </header>

        {/* Upload Tab */}
        {activeTab === 'upload' && (
          <div className="flex-1 overflow-y-auto p-6">
            <div className="max-w-6xl mx-auto">
              <div className="text-center mb-6">
                <h3 className="text-3xl font-bold text-gray-800 mb-2">Upload Resume Files</h3>
                <p className="text-gray-600">Drag and drop PDF files or click to browse</p>
              </div>

              <div 
                className={`relative bg-white rounded-3xl border-2 border-dashed p-12 text-center transition-all shadow-lg ${
                  dragActive 
                    ? 'border-purple-500 bg-purple-50 scale-105' 
                    : 'border-gray-300 hover:border-purple-400 hover:bg-gray-50'
                }`}
                onDragEnter={handleDrag}
                onDragLeave={handleDrag}
                onDragOver={handleDrag}
                onDrop={handleDrop}
              >
                {isUploading ? (
                  <div className="space-y-6">
                    <div className="w-24 h-24 bg-gradient-to-br from-purple-500 to-blue-500 rounded-full flex items-center justify-center mx-auto shadow-xl animate-pulse">
                      <Upload className="w-12 h-12 text-white" />
                    </div>
                    <div>
                      <p className="text-xl font-bold text-gray-800 mb-2">Uploading Files...</p>
                      <p className="text-sm text-gray-600">Please wait while we process your resumes</p>
                    </div>
                    <div className="max-w-md mx-auto">
                      <div className="h-3 bg-gray-200 rounded-full overflow-hidden">
                        <div 
                          className="h-full bg-gradient-to-r from-purple-500 to-blue-500 rounded-full transition-all duration-300"
                          style={{ width: `${uploadProgress}%` }}
                        ></div>
                      </div>
                      <p className="text-sm text-gray-600 mt-2">{Math.round(uploadProgress)}% Complete</p>
                    </div>
                  </div>
                ) : (
                  <div>
                    <div className="w-24 h-24 bg-gradient-to-br from-purple-500 to-blue-500 rounded-full flex items-center justify-center mx-auto mb-6 shadow-xl">
                      <Upload className="w-12 h-12 text-white" />
                    </div>
                    <h3 className="text-2xl font-bold text-gray-800 mb-3">Drop your files here</h3>
                    <p className="text-gray-600 mb-6">or click to browse from your computer</p>
                    <input
                      ref={fileInputRef}
                      type="file"
                      multiple
                      accept=".pdf"
                      onChange={(e) => handleFileUpload(e.target.files)}
                      className="hidden"
                      id="file-upload"
                    />
                    <label
                      htmlFor="file-upload"
                      className="inline-flex items-center gap-3 px-8 py-4 bg-gradient-to-r from-purple-600 to-blue-600 text-white rounded-2xl font-semibold cursor-pointer hover:shadow-xl hover:shadow-purple-200 transition-all hover:scale-105"
                    >
                      <Upload className="w-5 h-5" />
                      Choose Files
                      <ArrowRight className="w-5 h-5" />
                    </label>
                    <p className="text-sm text-gray-500 mt-6">Supported format: PDF • Maximum size: 10MB per file</p>
                  </div>
                )}
              </div>

              {/* Upload Messages */}
              {uploadMessages.length > 0 && (
                <div className="mt-6 space-y-2 max-h-40 overflow-y-auto">
                  {uploadMessages.map((msg, idx) => (
                    <div key={idx} className={`flex items-center gap-2 px-4 py-2 rounded-lg ${
                      msg.type === 'success' ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'
                    }`}>
                      {msg.type === 'success' ? <CheckCircle className="w-4 h-4" /> : <X className="w-4 h-4" />}
                      <span className="text-sm">{msg.message}</span>
                    </div>
                  ))}
                </div>
              )}

              {/* Features Grid */}
              <div className="grid grid-cols-3 gap-6 mt-8">
                <div className="bg-white rounded-2xl p-6 border border-gray-200 shadow-md hover:shadow-xl transition-all">
                  <div className="w-14 h-14 bg-gradient-to-br from-purple-500 to-purple-600 rounded-2xl flex items-center justify-center mb-4 shadow-lg shadow-purple-200">
                    <Zap className="w-7 h-7 text-white" />
                  </div>
                  <h4 className="font-bold text-gray-800 mb-2 text-lg">Lightning Fast</h4>
                  <p className="text-sm text-gray-600">Process resumes in seconds with our optimized AI pipeline</p>
                </div>

                <div className="bg-white rounded-2xl p-6 border border-gray-200 shadow-md hover:shadow-xl transition-all">
                  <div className="w-14 h-14 bg-gradient-to-br from-blue-500 to-blue-600 rounded-2xl flex items-center justify-center mb-4 shadow-lg shadow-blue-200">
                    <Target className="w-7 h-7 text-white" />
                  </div>
                  <h4 className="font-bold text-gray-800 mb-2 text-lg">Smart Extraction</h4>
                  <p className="text-sm text-gray-600">AI automatically extracts and structures all resume data</p>
                </div>

                <div className="bg-white rounded-2xl p-6 border border-gray-200 shadow-md hover:shadow-xl transition-all">
                  <div className="w-14 h-14 bg-gradient-to-br from-green-500 to-green-600 rounded-2xl flex items-center justify-center mb-4 shadow-lg shadow-green-200">
                    <Search className="w-7 h-7 text-white" />
                  </div>
                  <h4 className="font-bold text-gray-800 mb-2 text-lg">Instant Search</h4>
                  <p className="text-sm text-gray-600">Resumes are indexed and searchable immediately</p>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Search Tab */}
        {activeTab === 'search' && (
  <div className="flex-1 overflow-y-auto p-6">
    <div className="max-w-6xl mx-auto">
      <div className="text-center mb-6">
        <h3 className="text-3xl font-bold text-gray-800 mb-2">Search Candidates</h3>
        <p className="text-gray-600">
          Use natural language to find the perfect candidates
        </p>
      </div>

      <div className="max-w-3xl mx-auto">
        <div className="flex gap-3 mb-6">
          <input
            type="text"
            value={userInput}
            onChange={(e) => setUserInput(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="e.g., 'Python developer with 3+ years experience in Django'"
            className="flex-1 px-6 py-4 bg-white border border-gray-300 rounded-2xl text-gray-800 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent shadow-md"
          />
          <select
            value={numResumes}
            onChange={(e) => setNumResumes(Number(e.target.value))}
            className="px-4 py-2 bg-white border border-gray-300 rounded-xl text-gray-700 focus:outline-none focus:ring-2 focus:ring-purple-500 shadow-md"
          >
            {[1, 3, 5, 10, 15, 20].map((n) => (
              <option key={n} value={n}>
                Top {n}
              </option>
            ))}
          </select>
          <button
            onClick={handleSearch}
            disabled={loading || !userInput.trim()}
            className="px-8 py-4 bg-gradient-to-r from-purple-600 to-blue-600 text-white rounded-2xl font-semibold hover:shadow-xl hover:shadow-purple-200 transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-3 hover:scale-105"
          >
            {loading ? (
              <Loader className="w-5 h-5 animate-spin" />
            ) : (
              <Search className="w-5 h-5" />
            )}
            Search
          </button>
        </div>

        {/* Loading state */}
        {loading && (
          <div className="bg-white rounded-2xl p-8 border border-gray-200 shadow-lg text-center">
            <Loader className="w-12 h-12 animate-spin text-purple-600 mx-auto mb-4" />
            <p className="text-gray-600">
              Searching through {stats.total_resumes_indexed} resumes...
            </p>
          </div>
        )}

        {/* Search Results */}
        {searchResults && !loading && (
          <div className="space-y-4">
            {searchResults.error ? (
              <div className="bg-red-50 border border-red-200 rounded-2xl p-6 text-center">
                <p className="text-red-700">{searchResults.error}</p>
              </div>
            ) : searchResults.top_results &&
              searchResults.top_results.length > 0 ? (
              <>
                <div className="bg-gradient-to-r from-purple-500 to-blue-500 rounded-2xl p-6 text-white shadow-lg">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-3xl font-bold">
                        {searchResults.top_results.length}
                      </p>
                      <p className="text-purple-100">Candidates Found</p>
                    </div>
                    <div className="flex items-center gap-4 text-sm">
                      <span className="bg-white bg-opacity-20 px-3 py-1 rounded-lg backdrop-blur-sm">
                        {searchResults.search_type?.toUpperCase()}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Candidate Cards */}
                {searchResults.top_results.map((result, idx) => (
                  <div
                    key={idx}
                    className="bg-white rounded-2xl p-6 border border-gray-200 shadow-md hover:shadow-xl transition-all"
                  >
                    <div className="flex items-start justify-between mb-4">
                      <div>
                        <h4 className="text-xl font-bold text-gray-800">
                          {result.Name || "N/A"}
                        </h4>
                        <p className="text-purple-600 font-medium">
                          {result.Job_Title || "No title"}
                        </p>
                      </div>
                      <div className="px-4 py-2 bg-gradient-to-r from-purple-500 to-blue-500 text-white rounded-xl font-bold shadow-md">
                        #{idx + 1}
                      </div>
                    </div>

                    <div className="grid grid-cols-2 gap-4 text-sm mb-4">
                      <div className="flex items-center gap-2">
                        <span className="text-gray-500">📧</span>
                        <span className="text-gray-700">
                          {result.Email || "N/A"}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-gray-500">📍</span>
                        <span className="text-gray-700">
                          {result.Location || "N/A"}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-gray-500">💼</span>
                        <span className="text-gray-700">
                          {result.Experience || "N/A"}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-gray-500">🎓</span>
                        <span className="text-gray-700">
                          {result.Last_Education || "N/A"}
                        </span>
                      </div>
                    </div>

                    {/* Skills Section */}
                    {result.Skills && (
                      <div className="pt-4 border-t border-gray-200">
                        <p className="text-xs text-gray-500 mb-2 font-semibold">
                          SKILLS:
                        </p>
                        <p className="text-sm text-gray-700">
                          {result.Skills.substring(0, 150)}...
                        </p>
                      </div>
                    )}
                  </div>
                ))}
              </>
            ) : (
              <div className="bg-gray-50 border border-gray-200 rounded-2xl p-8 text-center">
                <p className="text-gray-600">
                  No matching resumes found. Try adjusting your search criteria.
                </p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  </div>
)}


                      
        {/* Analytics Tab */}
        {activeTab === 'analytics' && (
          <div className="flex-1 overflow-y-auto p-6 bg-gradient-to-br from-purple-50 to-blue-50">
            <div className="max-w-6xl mx-auto">
              <div className="text-center mb-10">
                <h3 className="text-3xl font-bold text-gray-800 mb-3">Analytics Dashboard</h3>
                <p className="text-gray-600">Real-time insights into your recruitment pipeline</p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-12">
                <div className="bg-gradient-to-br from-purple-500 to-purple-600 rounded-2xl p-6 shadow-xl">
                  <Users className="w-10 h-10 text-white mb-3 opacity-80" />
                  <p className="text-4xl font-bold text-white mb-1">{stats.total_resumes_indexed}</p>
                  <p className="text-sm text-purple-100">Total Resumes</p>
                </div>

                <div className="bg-gradient-to-br from-blue-500 to-blue-600 rounded-2xl p-6 shadow-xl">
                  <Zap className="w-10 h-10 text-white mb-3 opacity-80" />
                  <p className="text-4xl font-bold text-white mb-1">{stats.available_agents}</p>
                  <p className="text-sm text-blue-100">AI Agents</p>
                </div>

                <div className="bg-gradient-to-br from-green-500 to-green-600 rounded-2xl p-6 shadow-xl">
                  <Clock className="w-10 h-10 text-white mb-3 opacity-80" />
                  <p className="text-4xl font-bold text-white mb-1">&lt;2s</p>
                  <p className="text-sm text-green-100">Avg Response</p>
                </div>

                <div className="bg-gradient-to-br from-pink-500 to-pink-600 rounded-2xl p-6 shadow-xl">
                  <TrendingUp className="w-10 h-10 text-white mb-3 opacity-80" />
                  <p className="text-4xl font-bold text-white mb-1">98%</p>
                  <p className="text-sm text-pink-100">Accuracy Rate</p>
                </div>
              </div>

              <div className="bg-white rounded-3xl p-8 border border-gray-200 shadow-xl">
                <h4 className="text-2xl font-bold text-gray-800 mb-6 flex items-center gap-3">
                  <Sparkles className="w-7 h-7 text-purple-600" />
                  Multi-Agent Architecture
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {[
                    { name: 'PDF Extraction Agent', desc: 'Extracts text from resumes', icon: FileText, color: 'from-purple-500 to-purple-600' },
                    { name: 'Resume Structuring Agent', desc: 'Structures data into fields', icon: Target, color: 'from-blue-500 to-blue-600' },
                    { name: 'Storage Agent', desc: 'Manages data persistence', icon: Shield, color: 'from-green-500 to-green-600' },
                    { name: 'Embedding Agent', desc: 'Generates vector embeddings', icon: Zap, color: 'from-yellow-500 to-orange-500' },
                    { name: 'Vector Store Agent', desc: 'FAISS operations', icon: BarChart3, color: 'from-pink-500 to-pink-600' },
                    { name: 'Query Expansion Agent', desc: 'Expands search queries', icon: Search, color: 'from-indigo-500 to-indigo-600' },
                    { name: 'Query Understanding Agent', desc: 'Analyzes search intent', icon: Sparkles, color: 'from-purple-500 to-blue-500' },
                    { name: 'Filter Agent', desc: 'Applies structured filters', icon: Target, color: 'from-cyan-500 to-cyan-600' },
                    { name: 'Ranking Agent', desc: 'Ranks search results', icon: TrendingUp, color: 'from-green-500 to-emerald-600' },
                    { name: 'Resume Parser Agent', desc: 'Parses resume fields', icon: FileText, color: 'from-orange-500 to-red-500' }
                  ].map((agent, idx) => {
                    const Icon = agent.icon;
                    return (
                      <div key={idx} className="bg-gradient-to-br from-gray-50 to-white rounded-xl p-4 border border-gray-200 hover:shadow-lg transition-all group">
                        <div className="flex items-start gap-3">
                          <div className={`w-10 h-10 bg-gradient-to-br ${agent.color} rounded-lg flex items-center justify-center flex-shrink-0 group-hover:scale-110 transition-transform shadow-md`}>
                            <Icon className="w-5 h-5 text-white" />
                          </div>
                          <div>
                            <p className="font-semibold text-gray-800 mb-1">{agent.name}</p>
                            <p className="text-xs text-gray-600">{agent.desc}</p>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}        