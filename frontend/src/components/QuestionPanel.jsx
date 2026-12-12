import { CODING_PROBLEM } from '../constants/problem';

export default function QuestionPanel({ question }) {
  const activeQuestion = question || CODING_PROBLEM;
  const examples = Array.isArray(activeQuestion.examples) ? activeQuestion.examples : [];
  const constraints = Array.isArray(activeQuestion.constraints)
    ? activeQuestion.constraints
    : [];
  const description = Array.isArray(activeQuestion.description)
    ? activeQuestion.description
    : [];

  return (
    <section className="panel question-content" aria-label="Coding Problem">
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '8px',
          marginBottom: '10px',
        }}
      >
        <h2>{activeQuestion.title}</h2>
        <span className="badge badge-neutral">{activeQuestion.difficulty}</span>
      </div>

      <p style={{ fontWeight: 500, marginTop: 0 }}>{activeQuestion.prompt}</p>

      {description.map((paragraph, index) => (
        <p key={index} style={{ fontSize: '14px', color: 'var(--text-secondary)' }}>
          {paragraph}
        </p>
      ))}

      <h4>Examples</h4>
      {examples.map((example, idx) => (
        <div key={idx} className="example-block mono">
          <div>
            <strong>Example {idx + 1}:</strong>
          </div>
          <div>Input: {example.input}</div>
          <div>Output: {example.output}</div>
          {example.explanation && (
            <div style={{ color: 'var(--text-secondary)', marginTop: '4px' }}>
              Explanation: {example.explanation}
            </div>
          )}
        </div>
      ))}

      <h4>Constraints</h4>
      <ul className="constraint-list mono">
        {constraints.map((constraint, idx) => (
          <li key={idx}>{constraint}</li>
        ))}
      </ul>
    </section>
  );
}
