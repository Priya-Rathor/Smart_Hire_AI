import React, { useState, useEffect } from 'react';
import { Search, Upload, Trash2, FileText, Users, Activity, Clock, Target, CheckCircle, AlertCircle, Download, X, Menu, Info, Wrench, Code, ChevronRight, Zap, Brain, Database, Shield, TrendingUp, Star, ArrowRight, Play } from 'lucide-react';
import SmartHireAI from './AIbourd';
const API_BASE_URL = "http://127.0.0.1:8000";

export default function LandingpageAI() {
  const [showApp, setShowApp] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [activeTab, setActiveTab] = useState('help');
  const [chatHistory, setChatHistory] = useState([{
    role: 'assistant',
    content: 'welcome'
  }]);
  const [userQuery, setUserQuery] = useState('');
  const [stats, setStats] = useState({ total_resumes_indexed: 0, available_agents: 10 });
  const [isApiConnected, setIsApiConnected] = useState(false);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [isProcessing, setIsProcessing] = useState(false);
  const [isSearching, setIsSearching] = useState(false);
  const [activeFeature, setActiveFeature] = useState('semantic');

  useEffect(() => {
    checkApiHealth();
    fetchStats();
  }, []);

  const checkApiHealth = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/health`, { signal: AbortSignal.timeout(5000) });
      setIsApiConnected(response.ok);
    } catch (error) {
      setIsApiConnected(false);
    }
  };

  const fetchStats = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/stats`, { signal: AbortSignal.timeout(5000) });
      if (response.ok) {
        const data = await response.json();
        setStats(data);
      }
    } catch (error) {
      console.error('Failed to fetch stats');
    }
  };

  const handleFileUpload = (e) => {
    const files = Array.from(e.target.files);
    setUploadedFiles(files);
  };

  const processFiles = async () => {
    if (uploadedFiles.length === 0) return;
    
    setIsProcessing(true);
    const results = [];

    for (const file of uploadedFiles) {
      try {
        const formData = new FormData();
        formData.append('file', file);
        
        const response = await fetch(`${API_BASE_URL}/upload_resume/`, {
          method: 'POST',
          body: formData,
        });
        
        const result = await response.json();
        results.push({ file: file.name, success: response.ok, data: result });
      } catch (error) {
        results.push({ file: file.name, success: false, error: error.message });
      }
    }

    setIsProcessing(false);
    setUploadedFiles([]);
    fetchStats();
    
    const successCount = results.filter(r => r.success).length;
    addMessage('assistant', `✅ Processed ${successCount}/${results.length} files successfully!`);
  };

  const handleSearch = async () => {
    if (!userQuery.trim()) return;

    addMessage('user', userQuery);
    setIsSearching(true);

    try {
      const response = await fetch(`${API_BASE_URL}/search_resume/?query=${encodeURIComponent(userQuery)}&top_k=5`, {
        method: 'POST',
      });

      const data = await response.json();
      
      if (response.ok && data.top_results) {
        generateSearchResponse(data);
      } else {
        addMessage('assistant', `❌ Error: ${data.error || 'Search failed'}`);
      }
    } catch (error) {
      addMessage('assistant', `❌ Error: ${error.message}`);
    }

    setIsSearching(false);
    setUserQuery('');
  };

  const generateSearchResponse = (data) => {
    const { top_results } = data;
    
    if (top_results.length === 0) {
      addMessage('assistant', 'No matching resumes found. Try adjusting your search criteria.');
      return;
    }

    const message = {
      role: 'assistant',
      content: 'search_results',
      data: data
    };
    
    setChatHistory(prev => [...prev, message]);
  };

  const addMessage = (role, content) => {
    setChatHistory(prev => [...prev, { role, content }]);
  };

  const clearConversation = () => {
    setChatHistory([{ role: 'assistant', content: 'welcome' }]);
  };

  if (!showApp) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-purple-900 via-purple-800 to-indigo-900">
        {/* Navigation */}
        <nav className="border-b border-purple-700/50 backdrop-blur-sm bg-purple-900/50">
          <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 bg-gradient-to-br from-purple-400 to-pink-500 rounded-lg flex items-center justify-center">
                <Target className="w-5 h-5 text-white" />
              </div>
              <span className="text-xl font-bold text-white">SmartHire AI</span>
            </div>
            <div className="hidden md:flex items-center gap-8 text-sm text-purple-100">
              <a href="#features" className="hover:text-white transition-colors">Features</a>
              <a href="#how-it-works" className="hover:text-white transition-colors">How it works</a>
              <a onClick={SmartHireAI} className="hover:text-white transition-colors cursor-pointer">Resume Search
</a>


              <a href="#integrations" className="hover:text-white transition-colors">Integrations</a>
              <a href="#pricing" className="hover:text-white transition-colors">Pricing</a>
            </div>
            <div className="flex items-center gap-3">
              <button className="px-4 py-2 text-purple-100 hover:text-white transition-colors text-sm">
                Log in
              </button>
              <button 
                onClick={() => setShowApp(true)}
                className="px-5 py-2 bg-gradient-to-r from-purple-500 to-pink-500 text-white rounded-lg hover:shadow-lg hover:shadow-purple-500/50 transition-all text-sm font-medium"
              >
                Get started free
              </button>
            </div>
          </div>
        </nav>

        {/* Hero Section */}
        <div className="max-w-7xl mx-auto px-6 pt-20 pb-32">
          <div className="text-center mb-12">
            <div className="inline-block px-4 py-2 bg-purple-800/50 rounded-full text-purple-200 text-sm mb-6 backdrop-blur-sm">
              ✨ Powered by Multi-Agent AI System
            </div>
            <h1 className="text-6xl md:text-7xl font-bold text-white mb-6 leading-tight">
              AI automation you can<br />
              actually build and<br />
              orchestrate in real time
            </h1>
            <p className="text-xl text-purple-200 mb-8 max-w-2xl mx-auto">
              Transform your hiring process with intelligent resume screening.<br />
              Match candidates instantly with 10 specialized AI agents working together.
            </p>
            <div className="flex items-center justify-center gap-4">
              <button 
                onClick={() => setShowApp(true)}
                className="px-8 py-4 bg-gradient-to-r from-purple-500 to-pink-500 text-white rounded-lg hover:shadow-2xl hover:shadow-purple-500/50 transition-all font-semibold text-lg flex items-center gap-2"
              >
                Get started free
                <ArrowRight className="w-5 h-5" />
              </button>
              <button className="px-8 py-4 border border-purple-400 text-purple-100 rounded-lg hover:bg-purple-800/50 transition-all font-semibold text-lg flex items-center gap-2">
                <Play className="w-5 h-5" />
                Watch demo
              </button>
            </div>
            <p className="text-purple-300 text-sm mt-6">No credit card required • Free forever plan</p>
          </div>

          {/* Hero Image */}
          <div className="relative">
            <div className="absolute inset-0 bg-gradient-to-r from-purple-500/20 to-pink-500/20 blur-3xl"></div>
            <div className="relative bg-gradient-to-br from-purple-800/50 to-indigo-800/50 backdrop-blur-xl rounded-2xl p-8 border border-purple-500/30 shadow-2xl">
              <div className="flex items-center gap-4 mb-6">
                <div className="flex gap-2">
                  <div className="w-3 h-3 rounded-full bg-red-400"></div>
                  <div className="w-3 h-3 rounded-full bg-yellow-400"></div>
                  <div className="w-3 h-3 rounded-full bg-green-400"></div>
                </div>
                <div className="flex-1 bg-purple-900/50 rounded px-3 py-1 text-purple-200 text-sm">
                  Resume Screening Dashboard
                </div>
              </div>
              <div className="grid grid-cols-3 gap-6">
                <div className="col-span-2 space-y-4">
                  <div className="bg-gradient-to-br from-purple-600 to-pink-600 rounded-xl p-6 shadow-xl">
                    <h3 className="text-white font-semibold mb-4">Active Search Results</h3>
                    <div className="space-y-3">
                      {[1,2,3].map(i => (
                        <div key={i} className="bg-white/10 backdrop-blur-sm rounded-lg p-3 flex items-center gap-3">
                          <div className="w-10 h-10 bg-gradient-to-br from-purple-400 to-pink-400 rounded-full flex items-center justify-center text-white font-bold">
                            {i}
                          </div>
                          <div className="flex-1">
                            <div className="h-3 bg-white/20 rounded w-3/4 mb-2"></div>
                            <div className="h-2 bg-white/10 rounded w-1/2"></div>
                          </div>
                          <CheckCircle className="w-5 h-5 text-green-400" />
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
                <div className="space-y-4">
                  <div className="bg-purple-900/50 backdrop-blur-sm rounded-xl p-4 border border-purple-500/30">
                    <div className="text-purple-200 text-sm mb-2">Total Resumes</div>
                    <div className="text-3xl font-bold text-white">1,247</div>
                    <div className="text-green-400 text-xs flex items-center gap-1 mt-1">
                      <TrendingUp className="w-3 h-3" />
                      +12% this week
                    </div>
                  </div>
                  <div className="bg-purple-900/50 backdrop-blur-sm rounded-xl p-4 border border-purple-500/30">
                    <div className="text-purple-200 text-sm mb-2">Active Agents</div>
                    <div className="text-3xl font-bold text-white">10</div>
                    <div className="text-purple-300 text-xs mt-1">All systems operational</div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Trusted by brands */}
          <div className="mt-20 text-center">
            <p className="text-purple-300 text-sm mb-8">Trusted by innovative hiring teams</p>
            <div className="flex items-center justify-center gap-12 opacity-60">
              {['SONY', 'Bash', 'FINN', 'Spot', 'Nuki'].map(brand => (
                <div key={brand} className="text-2xl font-bold text-white">{brand}</div>
              ))}
            </div>
          </div>
        </div>

        {/* Features Section */}
        <div id="features" className="bg-white py-24">
          <div className="max-w-7xl mx-auto px-6">
            <div className="text-center mb-16">
              <h2 className="text-5xl font-bold text-gray-900 mb-4">
                Create anything. Orchestrate<br />everything.
              </h2>
              <p className="text-xl text-gray-600 max-w-3xl mx-auto">
                From a simple resume match to enterprise recruitment workflows, build and automate anything for your business—no IT help or coding skills needed.
              </p>
            </div>

            <div className="grid md:grid-cols-3 gap-8 mb-12">
              <div className="bg-gradient-to-br from-purple-50 to-pink-50 rounded-2xl p-8 border border-purple-100">
                <div className="w-14 h-14 bg-gradient-to-br from-purple-500 to-pink-500 rounded-xl flex items-center justify-center mb-6">
                  <Brain className="w-7 h-7 text-white" />
                </div>
                <h3 className="text-2xl font-bold text-gray-900 mb-3">Scale fast. Run efficiently</h3>
                <p className="text-gray-600 mb-4">
                  Build once. Run continuously. Automate workflows at any scale with our multi-agent system that adapts to your needs.
                </p>
                <a href="#" className="text-purple-600 font-semibold flex items-center gap-2 hover:gap-3 transition-all">
                  Learn more <ChevronRight className="w-4 h-4" />
                </a>
              </div>

              <div className="bg-gradient-to-br from-indigo-50 to-blue-50 rounded-2xl p-8 border border-indigo-100">
                <div className="w-14 h-14 bg-gradient-to-br from-indigo-500 to-blue-500 rounded-xl flex items-center justify-center mb-6">
                  <Zap className="w-7 h-7 text-white" />
                </div>
                <h3 className="text-2xl font-bold text-gray-900 mb-3">Design with speed and efficiency</h3>
                <p className="text-gray-600 mb-4">
                  Intuitive visual interface lets you create complex resume screening workflows in minutes, not hours.
                </p>
                <a href="#" className="text-indigo-600 font-semibold flex items-center gap-2 hover:gap-3 transition-all">
                  Learn more <ChevronRight className="w-4 h-4" />
                </a>
              </div>

              <div className="bg-gradient-to-br from-violet-50 to-purple-50 rounded-2xl p-8 border border-violet-100">
                <div className="w-14 h-14 bg-gradient-to-br from-violet-500 to-purple-500 rounded-xl flex items-center justify-center mb-6">
                  <Shield className="w-7 h-7 text-white" />
                </div>
                <h3 className="text-2xl font-bold text-gray-900 mb-3">Trust, security and control</h3>
                <p className="text-gray-600 mb-4">
                  Enterprise-grade security with full control over your data. GDPR compliant and SOC 2 certified.
                </p>
                <a href="#" className="text-violet-600 font-semibold flex items-center gap-2 hover:gap-3 transition-all">
                  Learn more <ChevronRight className="w-4 h-4" />
                </a>
              </div>
            </div>

            <div className="text-center">
              <button 
                onClick={() => setShowApp(true)}
                className="px-8 py-4 bg-gradient-to-r from-purple-600 to-pink-600 text-white rounded-xl hover:shadow-xl transition-all font-semibold inline-flex items-center gap-2"
              >
                Explore all features
                <ArrowRight className="w-5 h-5" />
              </button>
            </div>
          </div>
        </div>

        {/* How it Works Section */}
        <div id="how-it-works" className="bg-gradient-to-br from-gray-50 to-purple-50 py-24">
          <div className="max-w-7xl mx-auto px-6">
            <div className="text-center mb-16">
              <div className="inline-block px-4 py-2 bg-purple-100 rounded-full text-purple-700 text-sm mb-6 font-medium">
                PLATFORM
              </div>
              <h2 className="text-5xl font-bold text-gray-900 mb-4">
                Adapt at speed with visual-first<br />automation and AI
              </h2>
              <p className="text-xl text-gray-600 max-w-3xl mx-auto">
                Make empowers anyone to design, build and automate anything—from tasks and workflows to apps and systems.
              </p>
            </div>

            <div className="flex justify-center gap-4 mb-12">
              {['Semantic', 'Filtering', 'Skills', 'Design', 'AI', 'Scope'].map(feature => (
                <button
                  key={feature}
                  onClick={() => setActiveFeature(feature.toLowerCase())}
                  className={`px-6 py-3 rounded-xl font-medium transition-all ${
                    activeFeature === feature.toLowerCase()
                      ? 'bg-purple-600 text-white shadow-lg'
                      : 'bg-white text-gray-700 hover:bg-gray-100'
                  }`}
                >
                  {feature}
                </button>
              ))}
            </div>

            <div className="bg-white rounded-3xl shadow-2xl p-12 border border-gray-200">
              <div className="grid md:grid-cols-2 gap-12 items-center">
                <div>
                  <div className="bg-gradient-to-br from-purple-600 to-pink-600 rounded-2xl p-8 shadow-xl">
                    <div className="space-y-4">
                      <div className="flex items-center gap-3">
                        <div className="w-12 h-12 bg-white/20 backdrop-blur-sm rounded-xl flex items-center justify-center">
                          <Search className="w-6 h-6 text-white" />
                        </div>
                        <div className="flex-1 bg-white/10 rounded-lg p-3">
                          <div className="h-3 bg-white/30 rounded w-3/4"></div>
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        <div className="w-12 h-12 bg-white/20 backdrop-blur-sm rounded-xl flex items-center justify-center">
                          <Database className="w-6 h-6 text-white" />
                        </div>
                        <div className="flex-1 bg-white/10 rounded-lg p-3">
                          <div className="h-3 bg-white/30 rounded w-2/3"></div>
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        <div className="w-12 h-12 bg-white/20 backdrop-blur-sm rounded-xl flex items-center justify-center">
                          <Brain className="w-6 h-6 text-white" />
                        </div>
                        <div className="flex-1 bg-white/10 rounded-lg p-3">
                          <div className="h-3 bg-white/30 rounded w-4/5"></div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
                <div>
                  <h3 className="text-3xl font-bold text-gray-900 mb-4">IT automation</h3>
                  <p className="text-lg text-gray-600 mb-6">
                    Use semantic AI and multi-level filters to precisely find the perfect candidate match. Our intelligent system analyzes resumes across multiple dimensions including skills, experience, education, and cultural fit.
                  </p>
                  <button 
                    onClick={() => setShowApp(true)}
                    className="px-6 py-3 bg-purple-600 text-white rounded-xl hover:bg-purple-700 transition-colors font-semibold inline-flex items-center gap-2"
                  >
                    Explore AI
                    <ArrowRight className="w-5 h-5" />
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Integrations Section */}
        <div id="integrations" className="bg-white py-24">
          <div className="max-w-7xl mx-auto px-6 text-center">
            <h2 className="text-5xl font-bold text-gray-900 mb-4">
              3,000+ pre-built apps. Limitless<br />integration.
            </h2>
            <p className="text-xl text-gray-600 mb-12 max-w-3xl mx-auto">
              Use a rich ecosystem of connectors and modules that integrate with thousands of applications, APIs, and services like LinkedIn, Indeed, Greenhouse, and more.
            </p>

            <div className="flex justify-center gap-8 mb-12">
              {[
                { name: 'LinkedIn', color: 'from-blue-500 to-blue-600' },
                { name: 'Indeed', color: 'from-indigo-500 to-indigo-600' },
                { name: 'Greenhouse', color: 'from-green-500 to-green-600' },
                { name: 'Lever', color: 'from-purple-500 to-purple-600' },
                { name: 'Workday', color: 'from-orange-500 to-orange-600' },
                { name: 'SAP', color: 'from-cyan-500 to-cyan-600' },
              ].map(integration => (
                <div key={integration.name} className="flex flex-col items-center">
                  <div className={`w-16 h-16 bg-gradient-to-br ${integration.color} rounded-2xl shadow-lg mb-3`}></div>
                  <span className="text-sm text-gray-600">{integration.name}</span>
                </div>
              ))}
            </div>

            <button 
              onClick={() => setShowApp(true)}
              className="px-8 py-4 bg-gradient-to-r from-purple-600 to-pink-600 text-white rounded-xl hover:shadow-xl transition-all font-semibold inline-flex items-center gap-2"
            >
              See all apps
              <ArrowRight className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Testimonials Section */}
        <div className="bg-gradient-to-br from-purple-900 via-purple-800 to-indigo-900 py-24">
          <div className="max-w-7xl mx-auto px-6">
            <div className="text-center mb-16">
              <h2 className="text-5xl font-bold text-white mb-4">
                Leaders making it happen
              </h2>
              <p className="text-xl text-purple-200 max-w-3xl mx-auto">
                Thousands of HR teams automate recruitment processes and transform their hiring with ResumeAI every single day
              </p>
            </div>

            <div className="grid md:grid-cols-3 gap-8">
              {[
                { company: 'TechCorp', role: 'Head of Talent', quote: 'Reduced time-to-hire by 60% and improved candidate quality significantly.' },
                { company: 'StartupXYZ', role: 'HR Director', quote: 'The multi-agent system found candidates we would have missed with traditional methods.' },
                { company: 'Enterprise Inc', role: 'Recruitment Lead', quote: 'Processing 1000+ resumes now takes minutes instead of days.' }
              ].map((testimonial, i) => (
                <div key={i} className="bg-gradient-to-br from-purple-800/50 to-indigo-800/50 backdrop-blur-xl rounded-2xl p-8 border border-purple-500/30">
                  <div className="flex items-center gap-3 mb-6">
                    <div className="w-12 h-12 bg-gradient-to-br from-purple-400 to-pink-400 rounded-full"></div>
                    <div className="w-12 h-12 bg-gradient-to-br from-indigo-400 to-blue-400 rounded-full -ml-4"></div>
                  </div>
                  <p className="text-white text-lg mb-6">"{testimonial.quote}"</p>
                  <div>
                    <div className="text-purple-200 font-semibold">{testimonial.company}</div>
                    <div className="text-purple-300 text-sm">{testimonial.role}</div>
                  </div>
                  <div className="flex gap-1 mt-4">
                    {[...Array(5)].map((_, i) => (
                      <Star key={i} className="w-4 h-4 fill-yellow-400 text-yellow-400" />
                    ))}
                  </div>
                </div>
              ))}
            </div>

            <div className="text-center mt-12">
              <button className="px-8 py-4 bg-purple-700 hover:bg-purple-600 text-white rounded-xl transition-all font-semibold inline-flex items-center gap-2">
                Explore customer stories
                <ArrowRight className="w-5 h-5" />
              </button>
            </div>
          </div>
        </div>

        {/* CTA Section */}
        <div className="bg-gradient-to-r from-purple-600 to-pink-600 py-20">
          <div className="max-w-4xl mx-auto px-6 text-center">
            <h2 className="text-5xl font-bold text-white mb-6">
              Realize your business's full potential
            </h2>
            <p className="text-xl text-purple-100 mb-8">
              Start automating your recruitment process today. No credit card required.
            </p>
            <button 
              onClick={() => setShowApp(true)}
              className="px-10 py-5 bg-white text-purple-600 rounded-xl hover:shadow-2xl transition-all font-bold text-lg inline-flex items-center gap-2"
            >
              Get started free
              <ArrowRight className="w-6 h-6" />
            </button>
          </div>
        </div>

        {/* Footer */}
        <footer className="bg-gray-900 text-gray-400 py-12">
          <div className="max-w-7xl mx-auto px-6">
            <div className="grid md:grid-cols-4 gap-8 mb-8">
              <div>
                <h4 className="text-white font-semibold mb-4">Product</h4>
                <ul className="space-y-2 text-sm">
                  <li><a href="#" className="hover:text-white transition-colors">Features</a></li>
                  <li><a href="#" className="hover:text-white transition-colors">Integrations</a></li>
                  <li><a href="#" className="hover:text-white transition-colors">Pricing</a></li>
                  <li><a href="#" className="hover:text-white transition-colors">Security</a></li>
                </ul>
              </div>
              <div>
                <h4 className="text-white font-semibold mb-4">Resources</h4>
                <ul className="space-y-2 text-sm">
                  <li><a href="#" className="hover:text-white transition-colors">Documentation</a></li>
                  <li><a href="#" className="hover:text-white transition-colors">API Reference</a></li>
                  <li><a href="#" className="hover:text-white transition-colors">Help Center</a></li>
                  <li><a href="#" className="hover:text-white transition-colors">Community</a></li>
                </ul>
              </div>
              <div>
                <h4 className="text-white font-semibold mb-4">Company</h4>
                <ul className="space-y-2 text-sm">
                  <li><a href="#" className="hover:text-white transition-colors">About</a></li>
                  <li><a href="#" className="hover:text-white transition-colors">Careers</a></li>
                  <li><a href="#" className="hover:text-white transition-colors">Blog</a></li>
                  <li><a href="#" className="hover:text-white transition-colors">Contact</a></li>
                </ul>
              </div>
              <div>
                <h4 className="text-white font-semibold mb-4">Legal</h4>
                <ul className="space-y-2 text-sm">
                  <li><a href="#" className="hover:text-white transition-colors">Privacy</a></li>
                  <li><a href="#" className="hover:text-white transition-colors">Terms</a></li>
                  <li><a href="#" className="hover:text-white transition-colors">Security</a></li>
                  <li><a href="#" className="hover:text-white transition-colors">GDPR</a></li>
                </ul>
              </div>
            </div>
            <div className="border-t border-gray-800 pt-8 flex items-center justify-between text-sm">
              <p>© 2025 ResumeAI. All rights reserved.</p>
              <div className="flex items-center gap-6">
                <a href="#" className="hover:text-white transition-colors">Twitter</a>
                <a href="#" className="hover:text-white transition-colors">LinkedIn</a>
                <a href="#" className="hover:text-white transition-colors">GitHub</a>
              </div>
            </div>
          </div>
        </footer>
      </div>
    );
  }

  // Application Interface
  

 
}