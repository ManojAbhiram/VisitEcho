import { expect, test } from '@playwright/test'

test('staff and patient close a visit and revoke a caregiver recap', async ({ browser, page }) => {
  const patientContext = await browser.newContext({ viewport: { width: 375, height: 812 }, reducedMotion: 'reduce' })
  const patient = await patientContext.newPage()
  const caregiverContext = await browser.newContext()
  const caregiver = await caregiverContext.newPage()

  try {
    await page.goto('/staff')
    await page.getByLabel('Staff password').fill(process.env.VISITECHO_STAFF_PASSWORD || 'visitecho-local')
    await page.getByRole('button', { name: 'Sign in', exact: true }).click()
    await page.getByRole('button', { name: 'Create visit link', exact: true }).first().click()
    await page.getByRole('button', { name: 'Create link', exact: true }).click()
    await expect(page.getByRole('heading', { name: 'Visit link ready' })).toBeVisible()
    const privateLink = await page.getByLabel('Private link').inputValue()
    await page.getByRole('button', { name: 'Done', exact: true }).click()

    await patient.goto(privateLink)
    await expect(patient.getByRole('heading', { name: 'Start your clinic visit' })).toBeVisible()
    await expect(patient.getByRole('button', { name: 'తెలుగు' })).toBeVisible()
    await expect(patient.getByRole('button', { name: 'हिन्दी' })).toBeVisible()
    await patient.getByRole('button', { name: 'I agree', exact: true }).click()
    await patient.getByText('Simulated speech controls', { exact: true }).click()
    await patient.getByRole('button', { name: 'Try a voice response', exact: true }).click()
    const confirmedWording = patient.getByLabel('Patient-confirmed wording')
    await expect(confirmedWording).toHaveValue('A mild cough')
    await confirmedWording.fill('A mild cough at night')
    await patient.getByRole('button', { name: 'Continue', exact: true }).click()
    for (const answer of ['Three days', 'Mild', 'No other symptoms', 'None', 'None', 'None']) {
      await patient.getByRole('button', { name: 'Type instead', exact: true }).click()
      await patient.getByLabel('Your answer', { exact: true }).fill(answer)
      await patient.getByRole('button', { name: 'Continue', exact: true }).click()
    }
    await expect(patient.getByRole('heading', { name: 'Your answers were sent' })).toBeVisible()
    const reference = (await patient.getByText(/^Visit VE-/).textContent()).trim()
    await page.getByRole('button', { name: new RegExp(reference) }).click()
    await expect(page.getByText('A mild cough at night', { exact: true })).toBeVisible()
    await expect(page.getByText('Speech service transcript · A mild cough', { exact: true })).toBeVisible()
    await page.getByLabel('Instruction title').fill('Follow-up visit')
    await page.getByLabel('Patient-facing instruction').fill('Return to the clinic on Friday morning.')
    await page.getByRole('button', { name: 'Save draft', exact: true }).click()
    await page.getByRole('button', { name: 'Confirm plan v1', exact: true }).click()

    await expect(patient.getByRole('heading', { name: 'Return to the clinic on Friday morning.' })).toBeVisible()
    for (let attempt = 0; attempt < 3; attempt += 1) {
      await patient.getByRole('button', { name: 'Type instead', exact: true }).click()
      await patient.getByLabel('Your answer', { exact: true }).fill('I am unsure.')
      await patient.getByRole('button', { name: 'Continue', exact: true }).click()
    }
    await expect(patient.getByText('Clinic staff will help you review', { exact: false })).toBeVisible()
    await page.getByLabel('Resolution or corrected response').fill('The patient restated Friday morning correctly in person.')
    await page.getByRole('button', { name: 'Record resolution' }).click()
    await patient.getByRole('button', { name: 'Play my plan', exact: true }).click({ timeout: 12000 })
    await expect(patient.getByRole('button', { name: 'Pause playback', exact: true })).toBeVisible()
    await patient.getByRole('button', { name: 'Share recap', exact: true }).click()
    await patient.getByRole('button', { name: 'Create caregiver link' }).click()
    const caregiverLink = await patient.getByLabel('Caregiver link').inputValue()
    await caregiver.goto(caregiverLink)
    await expect(caregiver.getByRole('heading', { name: 'Care recap' })).toBeVisible()
    await expect(caregiver.getByText('Return to the clinic on Friday morning.')).toBeVisible()
    await patient.getByRole('button', { name: 'Revoke link', exact: true }).click()
    await expect(caregiver.getByRole('heading', { name: 'This recap is no longer available' })).toBeVisible()
    expect(await patient.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
    await patient.getByRole('button', { name: 'Close dialog', exact: true }).click()
    await patient.getByRole('button', { name: 'Delete visit', exact: true }).click()
    await patient.getByRole('dialog').getByRole('button', { name: 'Delete visit', exact: true }).click()
    await expect(patient.getByRole('heading', { name: 'Visit deleted' })).toBeVisible()
  } finally {
    await patientContext.close()
    await caregiverContext.close()
  }
})

test('landing page stays readable at clinic desktop and phone widths', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Care that stays with you.' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Open staff workspace' })).toBeVisible()
  await page.screenshot({ path: testInfo.outputPath('home-desktop.png') })
  await page.setViewportSize({ width: 375, height: 812 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375)
  await expect(page.getByRole('link', { name: 'Open a visit link' })).toBeVisible()
  await page.screenshot({ path: testInfo.outputPath('home-phone.png'), fullPage: true })
})

test('a captured fixture without a transcript opens the nurse handoff', async ({ page, request }) => {
  const origin = new URL(process.env.VISITECHO_TEST_URL || 'http://127.0.0.1:8000').origin
  const response = await request.post('/api/staff/login', { data: { password: process.env.VISITECHO_STAFF_PASSWORD || 'visitecho-local' } })
  const { token } = await response.json()
  const headers = { Authorization: 'Bearer ' + token }
  const invitation = await (await request.post('/api/staff/visits', { headers, data: {} })).json()
  await page.setViewportSize({ width: 375, height: 812 })
  try {
    await page.goto(new URL(invitation.patient_url, origin).href)
    await page.getByRole('button', { name: 'I agree', exact: true }).click()
    await page.getByText('Simulated speech controls', { exact: true }).click()
    await page.getByLabel('Voice fixture').selectOption('unreliable')
    await page.getByRole('button', { name: 'Try a voice response' }).click()
    await expect(page.getByRole('heading', { name: 'Please tell the nurse now' })).toBeVisible()
    await expect(page.getByText('Waiting for the nurse', { exact: true })).toBeVisible()
    const { visits } = await (await request.get('/api/staff/visits', { headers })).json()
    const urgent = visits.find(visit => visit.reference === invitation.reference)
    expect(urgent.status).toBe('urgent')
    for (const action of ['acknowledge', 'consult']) {
      const result = await request.post('/api/staff/visits/' + urgent.id + '/handoff', { headers, data: { action } })
      expect(result.ok()).toBeTruthy()
      if (action === 'acknowledge') await expect(page.getByText('Waiting for the nurse', { exact: true })).toBeVisible()
    }
    await expect(page.getByRole('heading', { name: 'Your answers were sent' })).toBeVisible()
  } finally {
    await request.post('/api/patient/' + invitation.patient_token + '/delete', { data: { confirm: true } })
    await request.post('/api/staff/logout', { headers, data: {} })
  }
})
