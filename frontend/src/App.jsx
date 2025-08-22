import React, { useState, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import CropRecommendation from './components/CropRecommendation';
import CropComparison from './components/CropComparison';
import LanguageSelector from './components/LanguageSelector';
import './i18n';

function App() {
  const { t } = useTranslation();
  const [activeTab, setActiveTab] = useState('recommendation');

  return (
    <div style={{minHeight: '100vh'}}>
      <LanguageSelector />
      <div className="container">
        <header style={{textAlign: 'center', marginBottom: '3rem'}}>
          <h1>{t('title')}</h1>
          <p style={{fontSize: '1.25rem', color: '#6b7280', maxWidth: '600px', margin: '0 auto'}}>
            {t('subtitle')}
          </p>
        </header>
        
        {/* Navigation Tabs */}
        <div className="app-navigation">
          <button 
            className={`nav-tab ${activeTab === 'recommendation' ? 'active' : ''}`}
            onClick={() => setActiveTab('recommendation')}
          >
            🌾 {t('form.title', { defaultValue: 'Crop Recommendations' })}
          </button>
          <button 
            className={`nav-tab ${activeTab === 'comparison' ? 'active' : ''}`}
            onClick={() => setActiveTab('comparison')}
          >
            🔬 {t('comparison.title', { defaultValue: 'Scenario Simulator' })}
          </button>
        </div>
        
        <main>
          {activeTab === 'recommendation' && <CropRecommendation />}
          {activeTab === 'comparison' && <CropComparison />}
        </main>
        
        <footer>
          <p>{t('footer')}</p>
        </footer>
      </div>
    </div>
  );
}

export default App;
