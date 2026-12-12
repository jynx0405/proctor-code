import Editor from '@monaco-editor/react';
import { LANGUAGE_OPTIONS } from '../constants/problem';

export default function CodeViewer({ code, language, height = '360px' }) {
  const langOption = LANGUAGE_OPTIONS.find((item) => item.value === language);
  const monacoLanguage = langOption ? langOption.monacoLang : 'plaintext';

  return (
    <div
      style={{
        border: '1px solid var(--border-color)',
        borderRadius: 'var(--radius-sm)',
        overflow: 'hidden',
      }}
    >
      <Editor
        height={height}
        language={monacoLanguage}
        value={code}
        theme="vs"
        options={{
          readOnly: true,
          domReadOnly: true,
          minimap: { enabled: false },
          fontSize: 13,
          scrollBeyondLastLine: false,
          wordWrap: 'on',
          lineNumbers: 'on',
        }}
      />
    </div>
  );
}
