"use client";

import React, { useState } from 'react';

type ScreenerRow = {
  ticker: string;
  name: string;
  current_price: number | null;
  ev_ebitda: number | null;
  pe: number | null;
  industry_pe: number | null;
  market_cap: number | null;
};

type ScanProgress = {
  done: number;
  total: number;
};

type ScreenerTab = 'overview' | 'result' | 'manual';

type ScreenerTableProps = {
  data: ScreenerRow[];
  resultData: ScreenerRow[];
  manualCheckData: ScreenerRow[];
  resultScanProgress: ScanProgress;
  scanningResults: boolean;
  activeTab: ScreenerTab;
  onActiveTabChange: (tab: ScreenerTab) => void;
  onSelectRow: (ticker: string) => void;
};

export default function ScreenerTable({
  data,
  resultData,
  manualCheckData,
  resultScanProgress,
  scanningResults,
  activeTab,
  onActiveTabChange,
  onSelectRow,
}: ScreenerTableProps) {
  const [searchTerm, setSearchTerm] = useState('');

  const activeData = activeTab === 'result'
    ? resultData
    : activeTab === 'manual'
    ? manualCheckData
    : data;
  const filtered = activeData.filter(r =>
    r.ticker.toLowerCase().includes(searchTerm.toLowerCase()) || 
    r.name.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="table-container">
      <div className="table-header-band">
        <div className="table-tabs">
          <button
            className={activeTab === 'overview' ? 'active' : ''}
            onClick={() => onActiveTabChange('overview')}
          >
            Overview
          </button>
          <button
            className={activeTab === 'result' ? 'active' : ''}
            onClick={() => onActiveTabChange('result')}
          >
            Result
            <span className="tab-count">{resultData.length}</span>
          </button>
          <button
            className={activeTab === 'manual' ? 'active' : ''}
            onClick={() => onActiveTabChange('manual')}
          >
            Check Manually
            <span className="tab-count">{manualCheckData.length}</span>
          </button>
        </div>
        <div className="table-filters">
          {(activeTab === 'result' || activeTab === 'manual') && scanningResults && (
            <span className="result-scan-status">
              Scanning {resultScanProgress.done}/{resultScanProgress.total}
            </span>
          )}
          <input 
            type="text" 
            placeholder="Search matches..." 
            value={searchTerm}
            onChange={e => setSearchTerm(e.target.value)}
            className="mini-search"
          />
          <button className="primary-btn">Filters <span>▼</span></button>
        </div>
      </div>

      <div className="table-scroll">
        <table className="terminal-table">
          <thead>
            <tr>
              <th style={{ textAlign: 'left' }}>TICKER</th>
              <th style={{ textAlign: 'left' }}>NAME</th>
              <th>LAST</th>
              <th>EV/EBITDA</th>
              <th>P/E</th>
              <th>IND P/E</th>
              <th>MKT CAP</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map(row => {
              const peOk = row.pe && row.industry_pe && row.pe < row.industry_pe;
              const evOk = row.ev_ebitda && row.ev_ebitda >= 5 && row.ev_ebitda <= 12;
              
              return (
                <tr key={row.ticker} onClick={() => onSelectRow(row.ticker)}>
                  <td style={{ textAlign: 'left' }} className="blue-text">{row.ticker.split('.')[0]}</td>
                  <td style={{ textAlign: 'left', color: 'var(--muted)' }}>{row.name.substring(0, 25)}</td>
                  <td>{row.current_price ? Number(row.current_price).toFixed(2) : '-'}</td>
                  
                  <td className={evOk ? 'green-text' : 'red-text'}>
                    {row.ev_ebitda !== null ? Number(row.ev_ebitda).toFixed(2) : '-'}
                  </td>
                  
                  <td className={peOk ? 'green-text' : 'red-text'}>
                    {row.pe !== null ? Number(row.pe).toFixed(2) : '-'}
                  </td>
                  
                  <td>{row.industry_pe !== null ? Number(row.industry_pe).toFixed(2) : '-'}</td>
                  <td>{row.market_cap ? (row.market_cap / 10000000).toFixed(2) + ' Cr' : '-'}</td>
                </tr>
              );
            })}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={7} className="empty-table-message">
                  {activeTab === 'result' && scanningResults
                    ? 'Finding stocks with score 5/9 or higher...'
                    : activeTab === 'manual' && scanningResults
                    ? 'Finding stocks that need manual checking...'
                    : 'No stocks found'}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
