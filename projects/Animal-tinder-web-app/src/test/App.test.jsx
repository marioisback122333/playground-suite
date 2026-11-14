import React from 'react';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import App from '../App';
import { ANIMAL_PROFILES } from '../data/animals';

describe('Pawsr Animal Tinder Application', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('renders the branding logo and navigation bar', () => {
    render(<App />);
    expect(screen.getByText(/pawsr/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Gold/i).length).toBeGreaterThan(0);
    expect(screen.getByTitle(/My Pet Profile/i)).toBeInTheDocument();
  });

  it('renders the initial animal card in the deck', () => {
    render(<App />);
    const firstPet = ANIMAL_PROFILES[0];
    expect(screen.getAllByText(new RegExp(firstPet.name, 'i')).length).toBeGreaterThan(0);
  });

  it('renders swipe buttons: Rewind, Pass, Super Like, Like, and Boost', () => {
    render(<App />);
    expect(screen.getByTitle(/^Rewind/i)).toBeInTheDocument();
    expect(screen.getByTitle(/^Pass/i)).toBeInTheDocument();
    expect(screen.getByTitle(/^Super Like/i)).toBeInTheDocument();
    expect(screen.getByTitle(/^Like/i)).toBeInTheDocument();
    expect(screen.getByTitle(/^Boost Profile/i)).toBeInTheDocument();
  });

  it('opens Discovery Settings filter modal when clicking filter icon', () => {
    render(<App />);
    const filterBtn = screen.getByTitle(/Discovery Filters/i);
    fireEvent.click(filterBtn);
    expect(screen.getByText(/Discovery Settings/i)).toBeInTheDocument();
    expect(screen.getByText(/Looking for Species/i)).toBeInTheDocument();
    expect(screen.getByText(/Maximum Distance/i)).toBeInTheDocument();
  });

  it('opens and closes Animal Passport modal', () => {
    render(<App />);
    const passportBtn = screen.getByTitle(/Change location with Animal Passport/i);
    fireEvent.click(passportBtn);
    expect(screen.getByText(/Animal Passport/i)).toBeInTheDocument();
    expect(screen.getByText(/Shibuya Cat Street/i)).toBeInTheDocument();
    expect(screen.getByText(/Hyde Bark/i)).toBeInTheDocument();
  });

  it('allows opening a chat conversation and sending quick treat interactions', async () => {
    render(<App />);
    // Click on Luna in matches
    const lunaButtons = screen.getAllByText(/Luna/i);
    fireEvent.click(lunaButtons[0]);

    // Should show chat view with Luna's details and quick treats
    expect(screen.getByText(/Quick Treats:/i)).toBeInTheDocument();
    const boneBtn = screen.getByText(/Bone/i);
    expect(boneBtn).toBeInTheDocument();

    fireEvent.click(boneBtn);

    // Expect sent message to appear
    await waitFor(() => {
      expect(screen.getByText(/Gives yummy bone treat/i)).toBeInTheDocument();
    });
  });

  it('opens Gold VIP modal and unlocks Secret Admirers', () => {
    render(<App />);
    const vipButtons = screen.getAllByText(/VIP/i);
    fireEvent.click(vipButtons[0]);

    expect(screen.getByText(/See who barks at you/i)).toBeInTheDocument();
    expect(screen.getByText(/CLAIM FREE VIP ACCESS/i)).toBeInTheDocument();

    // Click to claim free VIP
    fireEvent.click(screen.getByText(/CLAIM FREE VIP ACCESS/i));
    expect(screen.getByText(/VIP Gold perks activated!/i)).toBeInTheDocument();
  });
});
