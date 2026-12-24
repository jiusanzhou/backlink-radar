import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { ExternalLink } from './external-link';

describe('ExternalLink', () => {
  it('adds safe external-link behavior', () => {
    render(<ExternalLink url="https://example.com/evidence">Evidence</ExternalLink>);
    const link = screen.getByRole('link', { name: 'Evidence' });
    expect(link).toHaveAttribute('href', 'https://example.com/evidence');
    expect(link).toHaveAttribute('target', '_blank');
    expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  });

  it('degrades a dangerous URL to text without creating a link', () => {
    render(<ExternalLink url="javascript:alert(1)">Evidence</ExternalLink>);
    expect(screen.getByText('Evidence')).toBeVisible();
    expect(screen.queryByRole('link')).not.toBeInTheDocument();
  });
});
