"use client";

import { useState, useEffect, useRef } from "react";
import AnalysisResult from "@/components/AnalysisResult";
import ScreenerTable from "@/components/ScreenerTable";

export default function Home() {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";
  const [screenerData, setScreenerData] = useState<any[]>([]);
  const [resultRows, setResultRows] = useState<any[]>([]);
  const [manualCheckRows, setManualCheckRows] = useState<any[]>([]);
  const [resultScanProgress, setResultScanProgress] = useState({ done: 0, total: 0 });
  const [scanningResults, setScanningResults] = useState(false);
  const [activeScreenerTab, setActiveScreenerTab] = useState<'overview' | 'result' | 'manual'>('overview');
  const [loadingList, setLoadingList] = useState(true);

  const [analyzingTicker, setAnalyzingTicker] = useState<string | null>(null);
  const [result, setResult] = useState<any>(null);
  const [loadingAnal, setLoadingAnal] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(`${apiUrl}/screener-list`)
      .then(res => res.json())
      .then(data => {
        setScreenerData(data);
        setLoadingList(false);
      })
      .catch(err => {
        setError("Failed to load screener list");
        setLoadingList(false);
      });
  }, [apiUrl]);

  const scanController = useRef<AbortController | null>(null);

  const startScan = async () => {
    if (scanningResults || !screenerData.length) return;

    scanController.current = new AbortController();
    const scoredTickers = new Set<string>();

    setResultRows([]);
    setManualCheckRows([]);
    setResultScanProgress({ done: 0, total: screenerData.length });
    setScanningResults(true);

    for (let index = 0; index < screenerData.length; index++) {
      if (scanController.current?.signal.aborted) break;

      const row = screenerData[index];

      try {
        const response = await fetch(`${apiUrl}/analyze-score`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ticker: row.ticker }),
          signal: scanController.current.signal,
        });

        if (!response.ok) {
          setManualCheckRows(current => [...current, row]);
          scoredTickers.add(row.ticker);
          continue;
        }

        const analysis = await response.json();
        if (analysis.status === "manual_check") {
          setManualCheckRows(current => [...current, row]);
          scoredTickers.add(row.ticker);
          continue;
        }

        scoredTickers.add(row.ticker);

        if (Number(analysis.score) >= 5 && Number(analysis.max_score) === 9) {
          setResultRows(current => [...current, row]);
        }
      } catch (err: any) {
        if (err?.name !== "AbortError") {
          setManualCheckRows(current => [...current, row]);
          scoredTickers.add(row.ticker);
        }
      } finally {
        if (!scanController.current?.signal.aborted) {
          setResultScanProgress({ done: scoredTickers.size, total: screenerData.length });
        }
      }
    }

    if (!scanController.current?.signal.aborted) setScanningResults(false);
  };

  const stopScan = () => {
    if (scanController.current) {
      scanController.current.abort();
      setScanningResults(false);
    }
  };

  useEffect(() => {
    return () => {
      if (scanController.current) {
        scanController.current.abort();
      }
    };
  }, []);

  const handleAnalyze = async (ticker: string) => {
    setAnalyzingTicker(ticker);
    setLoadingAnal(true);
    setError("");
    setResult(null);

    try {
      const response = await fetch(`${apiUrl}/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ticker }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to analyze stock");
      }

      const data = await response.json();
      setResult(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoadingAnal(false);
    }
  };

  const handleBack = () => {
    setAnalyzingTicker(null);
    setResult(null);
  };

  return (
    <>
      <div className="terminal-top-bar">
        {analyzingTicker ? (
          <button className="back-btn" onClick={handleBack}>← Back to Screener</button>
        ) : (
          <div className="table-stats-bar" style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <span>TICKER <br/> <strong style={{color:'var(--fg)'}}>{screenerData.length} matches</strong></span>
            {!scanningResults ? (
              <button className="back-btn" onClick={startScan}>Start Auto-Scan</button>
            ) : (
              <button className="back-btn" style={{ background: '#ff4444', color: 'white', border: 'none' }} onClick={stopScan}>Stop Scan</button>
            )}
          </div>
        )}
      </div>

      <div className="terminal-workspace">
        {error && <div className="terminal-error">{error}</div>}
        
        {!analyzingTicker && (
          loadingList ? (
            <div className="terminal-loading">Loading market data...</div>
          ) : (
            <ScreenerTable
              data={screenerData}
              resultData={resultRows}
              manualCheckData={manualCheckRows}
              resultScanProgress={resultScanProgress}
              scanningResults={scanningResults}
              activeTab={activeScreenerTab}
              onActiveTabChange={setActiveScreenerTab}
              onSelectRow={handleAnalyze}
            />
          )
        )}

        {analyzingTicker && (
          loadingAnal ? (
            <div className="terminal-loading">Analyzing {analyzingTicker}...</div>
          ) : (
            result && <div className="analysis-grid-wrapper"><AnalysisResult result={result} /></div>
          )
        )}
      </div>
    </>
  );
}
