import React, { useState } from "react";
import {
  Upload,
  FileText,
  Target,
  TrendingUp,
  AlertCircle,
  CheckCircle,
  XCircle,
} from "lucide-react";

function CVJobMatcher() {
  const [cvFile, setCvFile] = useState(null);
  const [jobDescription, setJobDescription] = useState("");
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState(null);
  const [error, setError] = useState("");

  const handleSubmit = async () => {
    if (!cvFile || !jobDescription.trim()) {
      setError("Please upload a CV and enter a job description.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const formData = new FormData();
      formData.append("cv", cvFile);

      const jobBlob = new Blob([jobDescription], { type: "text/plain" });
      formData.append("job_description", jobBlob);

      const response = await fetch("http://localhost:8000/score", {
        method: "POST",
        body: formData,
      });

      const data = await response.json();
      console.log("API Response:", data); // For debugging

      if (response.ok && data.score !== undefined) {
        setResults(data);
      } else {
        setError(data.explanation || "An error occurred while processing.");
      }
    } catch (err) {
      setError("Failed to connect to the server. Please try again.");
      console.error("Error:", err);
    } finally {
      setLoading(false);
    }
  };

  const getScoreColor = (score) => {
    if (score >= 80) return "text-green-600 bg-green-50 border-green-200";
    if (score >= 60) return "text-blue-600 bg-blue-50 border-blue-200";
    if (score >= 40) return "text-yellow-600 bg-yellow-50 border-yellow-200";
    if (score >= 20) return "text-orange-600 bg-orange-50 border-orange-200";
    return "text-red-600 bg-red-50 border-red-200";
  };

  const getScoreIcon = (score) => {
    if (score >= 70) return <CheckCircle className="w-6 h-6 text-green-500" />;
    if (score >= 40) return <AlertCircle className="w-6 h-6 text-yellow-500" />;
    return <XCircle className="w-6 h-6 text-red-500" />;
  };

  const getScoreLabel = (score) => {
    if (score >= 80) return "Excellent Match";
    if (score >= 60) return "Good Match";
    if (score >= 40) return "Fair Match";
    if (score >= 20) return "Weak Match";
    return "Poor Match";
  };

  const getRecommendations = (score) => {
    if (score >= 80) {
      return [
        "Strong candidate - proceed with interview",
        "Consider fast-tracking this application",
        "Candidate meets most requirements",
      ];
    } else if (score >= 60) {
      return [
        "Good potential - schedule initial screening",
        "Review specific skill gaps in interview",
        "Consider for suitable role variations",
      ];
    } else if (score >= 40) {
      return [
        "May need additional training or experience",
        "Consider for junior or related positions",
        "Focus interview on transferable skills",
      ];
    } else {
      return [
        "Limited match with current requirements",
        "Consider if candidate has unique value proposition",
        "May be suitable for different role types",
      ];
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 py-8">
      <div className="max-w-4xl mx-auto px-4">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-gray-900 mb-2">
            CV-Job Description Matcher
          </h1>
          <p className="text-gray-600">
            AI-powered candidate screening and analysis
          </p>
        </div>

        <div className="grid md:grid-cols-2 gap-6">
          {/* Input Panel */}
          <div className="bg-white rounded-lg shadow-md p-6">
            <h2 className="text-xl font-semibold mb-4 flex items-center">
              <Upload className="w-5 h-5 mr-2 text-blue-600" />
              Upload Documents
            </h2>

            <div className="space-y-4">
              <div>
                <div className="block text-sm font-medium text-gray-700 mb-2">
                  CV Upload (PDF)
                </div>
                <div className="border-2 border-dashed border-gray-300 rounded-lg p-4 text-center hover:border-blue-400 transition-colors">
                  <input
                    type="file"
                    accept="application/pdf"
                    onChange={(e) => setCvFile(e.target.files[0])}
                    className="hidden"
                    id="cv-upload"
                  />
                  <div
                    onClick={() => document.getElementById("cv-upload").click()}
                    className="cursor-pointer"
                  >
                    <FileText className="w-8 h-8 text-gray-400 mx-auto mb-2" />
                    {cvFile ? (
                      <p className="text-sm text-green-600 font-medium">
                        {cvFile.name}
                      </p>
                    ) : (
                      <p className="text-sm text-gray-500">
                        Click to upload CV
                      </p>
                    )}
                  </div>
                </div>
              </div>

              <div>
                <div className="block text-sm font-medium text-gray-700 mb-2">
                  Job Description
                </div>
                <textarea
                  rows={6}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none"
                  placeholder="Paste the complete job description here..."
                  value={jobDescription}
                  onChange={(e) => setJobDescription(e.target.value)}
                />
              </div>

              {error && (
                <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-md text-sm">
                  {error}
                </div>
              )}

              <button
                onClick={handleSubmit}
                disabled={loading}
                className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-blue-300 text-white font-medium py-3 px-4 rounded-md transition-colors flex items-center justify-center"
              >
                {loading ? (
                  <>
                    <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2"></div>
                    Analyzing...
                  </>
                ) : (
                  <>
                    <Target className="w-4 h-4 mr-2" />
                    Analyze Match
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Results Panel */}
          <div className="bg-white rounded-lg shadow-md p-6">
            <h2 className="text-xl font-semibold mb-4 flex items-center">
              <TrendingUp className="w-5 h-5 mr-2 text-green-600" />
              Analysis Results
            </h2>

            {results ? (
              <div className="space-y-6">
                {/* Overall Score */}
                <div className="text-center">
                  <div
                    className={`inline-flex items-center px-6 py-4 rounded-lg border-2 ${getScoreColor(
                      results.score
                    )}`}
                  >
                    <div className="text-center">
                      <div className="flex items-center justify-center mb-1">
                        {getScoreIcon(results.score)}
                        <span className="ml-2 text-3xl font-bold">
                          {results.score}%
                        </span>
                      </div>
                      <p className="text-sm font-medium">
                        {getScoreLabel(results.score)}
                      </p>
                    </div>
                  </div>
                </div>

                {/* Explanation */}
                <div className="bg-gray-50 rounded-lg p-4">
                  <h3 className="font-semibold text-gray-800 mb-2">
                    Analysis Summary
                  </h3>
                  <p className="text-gray-600 text-sm leading-relaxed">
                    {results.explanation}
                  </p>
                </div>

                {/* Score Interpretation */}
                <div>
                  <h3 className="font-semibold text-gray-800 mb-3">
                    Score Interpretation
                  </h3>
                  <div className="bg-blue-50 rounded-lg p-4">
                    <div className="flex items-center mb-2">
                      <div className="w-3 h-3 bg-blue-500 rounded-full mr-2"></div>
                      <span className="text-sm font-medium text-blue-800">
                        What this score means:
                      </span>
                    </div>
                    <ul className="text-sm text-blue-700 space-y-1 ml-5">
                      <li>• 80-100%: Excellent match, strong candidate</li>
                      <li>• 60-79%: Good match, worth interviewing</li>
                      <li>• 40-59%: Fair match, some gaps exist</li>
                      <li>• 20-39%: Weak match, significant gaps</li>
                      <li>• 0-19%: Poor match, limited relevance</li>
                    </ul>
                  </div>
                </div>

                {/* Recommendations */}
                <div>
                  <h3 className="font-semibold text-gray-800 mb-3 flex items-center">
                    <AlertCircle className="w-4 h-4 mr-1 text-blue-600" />
                    Recommendations
                  </h3>
                  <ul className="space-y-2">
                    {getRecommendations(results.score).map((rec, index) => (
                      <li
                        key={index}
                        className="text-sm text-gray-600 flex items-start"
                      >
                        <span className="text-blue-500 mr-2 mt-1">•</span>
                        <span>{rec}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                {/* Next Steps */}
                <div className="border-t pt-4">
                  <h3 className="font-semibold text-gray-800 mb-2">
                    Next Steps
                  </h3>
                  <div className="flex flex-wrap gap-2">
                    {results.score >= 60 ? (
                      <>
                        <span className="px-3 py-1 bg-green-100 text-green-700 text-xs rounded-full">
                          Schedule Interview
                        </span>
                        <span className="px-3 py-1 bg-blue-100 text-blue-700 text-xs rounded-full">
                          Review Portfolio
                        </span>
                      </>
                    ) : results.score >= 40 ? (
                      <>
                        <span className="px-3 py-1 bg-yellow-100 text-yellow-700 text-xs rounded-full">
                          Phone Screening
                        </span>
                        <span className="px-3 py-1 bg-blue-100 text-blue-700 text-xs rounded-full">
                          Skills Assessment
                        </span>
                      </>
                    ) : (
                      <>
                        <span className="px-3 py-1 bg-red-100 text-red-700 text-xs rounded-full">
                          Consider Other Roles
                        </span>
                        <span className="px-3 py-1 bg-gray-100 text-gray-700 text-xs rounded-full">
                          Keep in Database
                        </span>
                      </>
                    )}
                  </div>
                </div>
              </div>
            ) : (
              <div className="text-center py-12">
                <FileText className="w-12 h-12 text-gray-300 mx-auto mb-4" />
                <p className="text-gray-500">
                  Upload documents to see analysis results
                </p>
                <p className="text-sm text-gray-400 mt-2">
                  The AI will analyze CV compatibility with job requirements
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default CVJobMatcher;
